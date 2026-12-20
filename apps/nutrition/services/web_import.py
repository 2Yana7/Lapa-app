import ipaddress
import json
import re
import socket
from http.cookiejar import Cookie, CookieJar
from dataclasses import asdict, dataclass, field
from html import unescape
from html.parser import HTMLParser
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlparse
from urllib.request import (
    HTTPCookieProcessor,
    HTTPRedirectHandler,
    Request,
    build_opener,
)

from .ingredients import extract_energy_kcal_per_100g


MAX_PAGE_BYTES = 2_000_000
REQUEST_TIMEOUT_SECONDS = 20
# сколько видимого текста страницы отдаём нейросети: с запасом на состав,
# добавки и анализ, но без меню, отзывов и подвала (~3 тыс. токенов)
LLM_TEXT_CHARS = 9000
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0.0.0 Safari/537.36"
)


class FoodPageImportError(ValueError):
    pass


@dataclass(frozen=True)
class ImportedFoodPage:
    source_url: str
    source_title: str
    name: str
    brand: str
    composition_text: str
    target_species: str
    life_stage: str
    dietary_profile: str
    feeding_purpose: str
    food_form: str
    is_for_neutered: bool
    energy_kcal_per_100g: float | None
    warnings: list[str]
    # видимый текст карточки для разбора нейросетью; в ответ API не входит
    page_text: str = field(default="", repr=False)

    def as_dict(self):
        data = asdict(self)
        data.pop("page_text")
        return data


def import_food_page(url: str) -> ImportedFoodPage:
    validated_url = validate_public_url(url)
    headers = {
        "User-Agent": USER_AGENT,
        "Accept": "text/html,application/xhtml+xml",
        "Accept-Language": "ru,en;q=0.8",
    }
    cookie_jar = CookieJar()
    opener = build_opener(
        _SafeRedirectHandler(),
        HTTPCookieProcessor(cookie_jar),
    )

    try:
        final_url, content_type, raw_html = _load_html(
            opener,
            validated_url,
            headers,
        )
        if _is_js_cookie_challenge(raw_html):
            _solve_js_cookie_challenge(cookie_jar, final_url)
            final_url, content_type, raw_html = _load_html(
                opener,
                final_url,
                headers,
            )
            if _is_js_cookie_challenge(raw_html):
                raise FoodPageImportError(
                    "Сайт не разрешил автоматическое чтение страницы. "
                    "Скопируйте состав из карточки товара вручную."
                )
    except FoodPageImportError:
        raise
    except HTTPError as error:
        raise FoodPageImportError(
            f"Сайт вернул ошибку {error.code}. Можно вставить данные с упаковки вручную."
        ) from error
    except (URLError, TimeoutError, OSError) as error:
        raise FoodPageImportError(
            "Не удалось загрузить страницу. Возможно, сайт блокирует автоматическое чтение."
        ) from error

    encoding_match = re.search(r"charset=([\w-]+)", content_type, re.IGNORECASE)
    encoding = encoding_match.group(1) if encoding_match else "utf-8"
    try:
        html = raw_html.decode(encoding, errors="replace")
    except LookupError:
        html = raw_html.decode("utf-8", errors="replace")

    return extract_food_page(html, final_url)


def _load_html(opener, url: str, headers: dict[str, str]) -> tuple[str, str, bytes]:
    with opener.open(
        Request(url, headers=headers),
        timeout=REQUEST_TIMEOUT_SECONDS,
    ) as response:
        final_url = validate_public_url(response.geturl())
        content_type = response.headers.get("Content-Type", "")
        if "html" not in content_type.lower():
            raise FoodPageImportError("Ссылка должна вести на HTML-страницу товара.")
        raw_html = response.read(MAX_PAGE_BYTES + 1)

    if len(raw_html) > MAX_PAGE_BYTES:
        raise FoodPageImportError("Страница слишком большая для безопасной обработки.")
    return final_url, content_type, raw_html


def _is_js_cookie_challenge(raw_html: bytes) -> bool:
    return all(
        marker in raw_html
        for marker in (
            b"get_jhash",
            b"__js_p_",
            b"__jhash_",
            b"window.location.href",
        )
    )


def _solve_js_cookie_challenge(cookie_jar: CookieJar, url: str) -> None:
    challenge_cookie = next(
        (cookie for cookie in cookie_jar if cookie.name == "__js_p_"),
        None,
    )
    if challenge_cookie is None:
        raise FoodPageImportError(
            "Сайт запросил проверку браузера. Скопируйте состав вручную."
        )

    parts = challenge_cookie.value.split(",")
    try:
        code = int(parts[0])
    except (IndexError, ValueError) as error:
        raise FoodPageImportError(
            "Сайт запросил проверку браузера. Скопируйте состав вручную."
        ) from error

    parsed = urlparse(url)
    domain = parsed.hostname or ""
    secure = len(parts) > 2 and parts[2] == "1"
    _set_cookie(
        cookie_jar,
        domain=domain,
        name="__jhash_",
        value=str(_challenge_hash(code)),
        secure=secure,
    )
    _set_cookie(
        cookie_jar,
        domain=domain,
        name="__jua_",
        value=quote(USER_AGENT, safe="~-._"),
        secure=secure,
    )


def _challenge_hash(code: int) -> int:
    value = 123456789
    result = 0
    for index in range(1677696):
        value = (
            (value + code)
            ^ (value + (value % 3) + (value % 17) + code)
            ^ index
        ) % 16776960
        if value % 117 == 0:
            result = (result + 1) % 1111
    return result


def _set_cookie(
    cookie_jar: CookieJar,
    *,
    domain: str,
    name: str,
    value: str,
    secure: bool,
) -> None:
    cookie_jar.set_cookie(
        Cookie(
            version=0,
            name=name,
            value=value,
            port=None,
            port_specified=False,
            domain=domain,
            domain_specified=True,
            domain_initial_dot=False,
            path="/",
            path_specified=True,
            secure=secure,
            expires=None,
            discard=True,
            comment=None,
            comment_url=None,
            rest={},
            rfc2109=False,
        )
    )


def validate_public_url(url: str) -> str:
    value = (url or "").strip()
    if not value:
        raise FoodPageImportError("Вставьте ссылку на страницу корма.")
    if len(value) > 2000:
        raise FoodPageImportError("Ссылка слишком длинная.")

    parsed = urlparse(value)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise FoodPageImportError("Поддерживаются только обычные ссылки http или https.")
    if parsed.username or parsed.password:
        raise FoodPageImportError("Ссылки с логином или паролем не поддерживаются.")
    if parsed.port not in {None, 80, 443}:
        raise FoodPageImportError("Нестандартный порт в ссылке не поддерживается.")

    hostname = parsed.hostname.rstrip(".").lower()
    if hostname == "localhost" or hostname.endswith(".localhost"):
        raise FoodPageImportError("Локальные адреса нельзя загружать через анализатор.")

    try:
        addresses = {
            item[4][0]
            for item in socket.getaddrinfo(hostname, parsed.port or 443)
        }
    except socket.gaierror as error:
        raise FoodPageImportError("Не удалось найти указанный сайт.") from error

    if not addresses or any(not ipaddress.ip_address(address).is_global for address in addresses):
        raise FoodPageImportError("Ссылка ведёт на недоступный внутренний адрес.")

    return value


def extract_food_page(html: str, source_url: str) -> ImportedFoodPage:
    parser = _ProductPageParser()
    parser.feed(html)
    products = _find_products(parser.json_ld)
    product = products[0] if products else {}

    name = _clean_text(str(product.get("name") or parser.meta.get("og:title") or ""))
    source_title = _clean_text(parser.title or name)
    brand_value = product.get("brand", "")
    if isinstance(brand_value, dict):
        brand_value = brand_value.get("name", "")
    brand = _clean_text(str(brand_value))

    description = product.get("description", "")
    if not isinstance(description, str):
        description = ""
    description = _strip_html(description)
    meta_description = _clean_text(
        parser.meta.get("og:description")
        or parser.meta.get("description")
        or ""
    )
    visible_text = _clean_text(" ".join(parser.text_chunks))
    page_text = _page_text_for_llm(name or parser.main_heading or parser.title, visible_text)
    combined_text = "\n".join(part for part in (description, visible_text) if part)
    composition_text = _extract_label_text(combined_text)
    url_path = urlparse(source_url).path.replace("-", " ")
    identity_text = " ".join((name, source_title, url_path)).lower()
    primary_text = " ".join(
        (identity_text, description.lower(), meta_description.lower())
    )
    product_context = _product_context(parser).lower()
    label_and_product_text = " ".join(
        (primary_text, product_context, composition_text.lower())
    )

    food_form = _infer_food_form(primary_text)
    if food_form == "unknown":
        food_form = _infer_food_form(product_context)

    feeding_purpose = _infer_feeding_purpose(primary_text)
    if feeding_purpose == "unknown":
        feeding_purpose = _infer_feeding_purpose(product_context)

    # «сухой/влажный» описывает основные рационы. Мягкая нарезка, палочки и
    # другие лакомства не должны превращаться во «влажный корм» из-за слов
    # «мягкий» или «влажность» в карточке
    if feeding_purpose == "treat":
        food_form = "unknown"

    warnings = []
    if not products:
        warnings.append(
            "Не все данные получилось заполнить автоматически — проверьте поля ниже."
        )
    if not composition_text:
        warnings.append("Состав не найден — вставьте его с упаковки вручную.")
    if not brand:
        warnings.append("Марка корма не найдена — укажите её вручную.")
    if feeding_purpose == "unknown":
        warnings.append(
            "Не удалось определить роль корма. Проверьте на упаковке, является ли он "
            "полнорационным, дополнительным или лакомством."
        )

    # вид в названии, заголовке и адресе относится именно к товару. SEO-текст
    # и описание страницы могут содержать пункты меню одновременно для кошек
    # и собак, поэтому обращаемся к ним только как к запасному источнику
    target_species = _detect_species(identity_text) or _infer_species(primary_text)

    return ImportedFoodPage(
        source_url=source_url,
        source_title=source_title,
        name=name,
        brand=brand,
        composition_text=composition_text,
        target_species=target_species,
        life_stage=_infer_life_stage(primary_text),
        dietary_profile=_infer_dietary_profile(identity_text),
        feeding_purpose=feeding_purpose,
        food_form=food_form,
        is_for_neutered=_infer_neutered(label_and_product_text),
        energy_kcal_per_100g=_extract_energy(label_and_product_text),
        warnings=warnings,
        page_text=page_text,
    )


def _page_text_for_llm(name: str, visible_text: str) -> str:
    # окно вокруг первого упоминания состава: в начале страницы обычно меню и
    # каталог, в конце — отзывы и подвал
    lower = visible_text.lower()
    anchors = [lower.find(word) for word in ("состав", "ингредиент") if lower.find(word) >= 0]
    start = max(0, min(anchors) - 1500) if anchors else 0
    excerpt = visible_text[start : start + LLM_TEXT_CHARS]
    return f"Товар: {name}\n\n{excerpt}" if name else excerpt


class _SafeRedirectHandler(HTTPRedirectHandler):
    def redirect_request(self, request, file_pointer, code, message, headers, new_url):
        validate_public_url(new_url)
        return super().redirect_request(
            request,
            file_pointer,
            code,
            message,
            headers,
            new_url,
        )


class _ProductPageParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.text_chunks = []
        self.json_ld = []
        self.meta = {}
        self.title = ""
        self.main_heading = ""
        self.main_heading_index = None
        self._skip_depth = 0
        self._capture_title = False
        self._capture_json_ld = False
        self._capture_main_heading = False
        self._buffer = []
        self._heading_buffer = []

    def handle_starttag(self, tag, attrs):
        attributes = {key.lower(): value or "" for key, value in attrs}
        if tag in {"style", "noscript"}:
            self._skip_depth += 1
        elif tag == "script":
            script_type = attributes.get("type", "").lower()
            if "ld+json" in script_type:
                self._capture_json_ld = True
                self._buffer = []
            else:
                self._skip_depth += 1
        elif tag == "title":
            self._capture_title = True
            self._buffer = []
        elif tag == "h1" and not self.main_heading:
            self._capture_main_heading = True
            self._heading_buffer = []
        elif tag == "meta":
            key = attributes.get("property") or attributes.get("name")
            content = attributes.get("content")
            if key and content:
                self.meta[key.lower()] = content

    def handle_endtag(self, tag):
        if tag in {"style", "noscript"} and self._skip_depth:
            self._skip_depth -= 1
        elif tag == "script":
            if self._capture_json_ld:
                value = "".join(self._buffer).strip()
                try:
                    self.json_ld.append(json.loads(value))
                except (json.JSONDecodeError, TypeError):
                    pass
                self._capture_json_ld = False
                self._buffer = []
            elif self._skip_depth:
                self._skip_depth -= 1
        elif tag == "title" and self._capture_title:
            self.title = _clean_text("".join(self._buffer))
            self._capture_title = False
            self._buffer = []
        elif tag == "h1" and self._capture_main_heading:
            self.main_heading = _clean_text("".join(self._heading_buffer))
            self.main_heading_index = len(self.text_chunks)
            self._capture_main_heading = False
            self._heading_buffer = []

    def handle_data(self, data):
        if self._capture_json_ld or self._capture_title:
            self._buffer.append(data)
        elif not self._skip_depth and data.strip():
            self.text_chunks.append(data)
            if self._capture_main_heading:
                self._heading_buffer.append(data)


def _find_products(value) -> list[dict]:
    products = []
    if isinstance(value, list):
        for item in value:
            products.extend(_find_products(item))
    elif isinstance(value, dict):
        value_type = value.get("@type")
        types = value_type if isinstance(value_type, list) else [value_type]
        if any(str(item).lower() == "product" for item in types):
            products.append(value)
        for child in value.values():
            if isinstance(child, (dict, list)):
                products.extend(_find_products(child))
    return products


def _extract_label_text(text: str) -> str:
    composition_markers = (
        "состав:",
    )
    ingredient_markers = (
        "ингредиенты:",
    )
    nutrient_markers = (
        "содержание питательных веществ",
        "аналитические компоненты",
        "аналитический состав",
        "гарантируемые показатели",
        "гарантированные показатели",
        "питательная ценность",
        "пищевая ценность",
    )
    lower = text.lower()
    composition_starts = [
        lower.find(marker)
        for marker in composition_markers
        if lower.find(marker) >= 0
    ]
    ingredient_starts = [
        lower.find(marker)
        for marker in ingredient_markers
        if lower.find(marker) >= 0
    ]
    nutrient_starts = [
        lower.find(marker)
        for marker in nutrient_markers
        if lower.find(marker) >= 0
    ]

    label_starts = composition_starts or ingredient_starts
    starts = label_starts + nutrient_starts
    if not starts:
        return ""

    start = min(starts)
    end = min(len(text), start + 6000)
    for stop_marker in (
        " отзывы ",
        " доставка ",
        " рекомендуем ",
        " похожие товары ",
        " условия хранения ",
        " способ употребления",
        " рекомендации к кормлению",
        " инструкции по кормлению",
    ):
        position = lower.find(stop_marker, start + 1)
        if position >= 0:
            end = min(end, position)

    extracted = _clean_text(text[start:end])
    section_pattern = (
        r"\s+(?=(?:состав|ингредиенты|добавки|пищевые добавки|питательные добавки|"
        r"аналитические компоненты|аналитический состав|гарантируемые показатели|"
        r"гарантированные показатели|питательная \(?(?:пищевая)?\)? ценность|"
        r"содержание питательных веществ|микроэлементы)\s*(?:\([^)]*\))?\s*(?::|\t|$))"
    )
    return re.sub(section_pattern, "\n", extracted, flags=re.IGNORECASE)


def _product_context(parser: _ProductPageParser) -> str:
    if parser.main_heading_index is None:
        return ""

    chunks = []
    for chunk in parser.text_chunks[parser.main_heading_index :]:
        cleaned = _clean_text(chunk)
        lower = cleaned.lower()
        if any(
            lower.startswith(marker)
            for marker in (
                "состав",
                "ингредиенты",
                "содержание питательных веществ",
                "аналитические компоненты",
                "гарантируемые показатели",
            )
        ):
            break
        chunks.append(cleaned)
        if sum(len(item) for item in chunks) >= 5000:
            break

    return _clean_text(" ".join(chunks))


def _detect_species(text: str) -> str | None:
    normalized = " " + re.sub(r"[-_/]+", " ", text.lower()) + " "
    cat_markers = (
        "для кошек",
        "для котов",
        "для котят",
        "кошач",
        "котят",
        " cat ",
        " kitten",
        "dla kosek",
        "dlya koshek",
        "dla kotov",
    )
    dog_markers = (
        "для собак",
        "для щенков",
        "собач",
        "щен",
        " dog ",
        " puppy",
        "dla sobak",
        "dlya sobak",
        "dla shchenkov",
    )
    cat_score = sum(marker in normalized for marker in cat_markers)
    dog_score = sum(marker in normalized for marker in dog_markers)
    if cat_score > dog_score:
        return "cat"
    if dog_score > cat_score:
        return "dog"
    return None


def _infer_species(text: str) -> str:
    return _detect_species(text) or "cat"


def _infer_life_stage(text: str) -> str:
    if any(
        word in text
        for word in (
            "котят",
            "щенк",
            "kotyat",
            "shchenk",
            "junior",
            "kitten",
            "puppy",
        )
    ):
        return "junior"
    if any(word in text for word in ("пожил", "senior", "старше 7")):
        return "senior"
    if any(word in text for word in ("взросл", "adult")):
        return "adult"
    return "all"


def _infer_food_form(text: str) -> str:
    if any(word in text for word in ("влажный", "консерв", "пауч", "в соусе", "в желе")):
        return "wet"
    if any(word in text for word in ("сухой", "гранул")):
        return "dry"
    return "unknown"


def _infer_feeding_purpose(text: str) -> str:
    if ("полнорацион" in text or "полноценный рацион" in text
            or re.search(r"\bcomplete(?:\s+and\s+balanced)?\s+(?:(?:dry|wet|pet)\s+)*(?:food|feed|diet)\b", text)):
        return "complete"
    if "лакомств" in text or "treat" in text:
        return "treat"
    if "дополнительн" in text or "complementary" in text:
        return "complementary"
    return "unknown"


def _infer_neutered(text: str) -> bool:
    return any(
        marker in text
        for marker in (
            "подходит для стерилизованных",
            "для стерилизованных котов",
            "для стерилизованных кошек",
            "sterilised",
            "sterilized",
        )
    )


def _infer_dietary_profile(text: str) -> str:
    profiles = (
        (("сустав", "mobility", "joint"), "joint_support"),
        (("почеч", "renal", "kidney"), "renal"),
        (("мочев", "urinary", "струвит"), "urinary"),
        (("гипоаллер", "hypoallergenic"), "hypoallergenic"),
        (("пищевар", "sensitive digestion"), "sensitive_digestion"),
        (("контроль веса", "weight control", "light"), "weight_control"),
        (("кожа и шерсть", "skin", "coat"), "skin_coat"),
        (("hairball", "комк"), "hairball"),
        (("dental", "зуб"), "dental"),
        (("cardiac", "серд"), "cardiac"),
        (("diabetic", "диабет"), "diabetic"),
        (("hepatic", "печен"), "hepatic"),
    )
    for keywords, profile in profiles:
        if any(keyword in text for keyword in keywords):
            return profile
    return "standard"


def _extract_energy(text: str) -> float | None:
    return extract_energy_kcal_per_100g(text)


def _strip_html(value: str) -> str:
    parser = _ProductPageParser()
    parser.feed(unescape(value))
    return _clean_text(" ".join(parser.text_chunks))


def _clean_text(value: str) -> str:
    return re.sub(r"\s+", " ", unescape(value)).strip()
