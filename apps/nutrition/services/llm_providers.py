"""Vision-модели для чтения этикеток.

Провайдер выбирается настройкой LLM_PROVIDER. Прямые Gemini и Claude, а также
OpenAI-совместимый шлюз Inferhold возвращают экземпляр одной Pydantic-схемы,
поэтому остальной код не зависит от выбранной модели.
"""

import os
from dataclasses import dataclass

from pydantic import BaseModel, ValidationError


class ProviderError(RuntimeError):
    """Модель не ответила, отказалась или вернула невалидные данные."""


class ProviderNotConfigured(ProviderError):
    pass


@dataclass(frozen=True)
class LabelImage:
    data: bytes
    media_type: str


class GeminiProvider:
    name = "gemini"
    default_models = ("gemini-2.5-flash", "")

    def __init__(self):
        if not (os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")):
            raise ProviderNotConfigured("Не задан GEMINI_API_KEY")

        from google import genai

        self._client = genai.Client()

    def extract(self, *, model, system, prompt, images, schema):
        from google.genai import errors, types

        contents = [
            types.Part.from_bytes(data=image.data, mime_type=image.media_type)
            for image in images
        ]
        contents.append(prompt)

        try:
            response = self._client.models.generate_content(
                model=model,
                contents=contents,
                config=types.GenerateContentConfig(
                    system_instruction=system,
                    response_mime_type="application/json",
                    response_schema=schema,
                ),
            )
        except errors.APIError as error:
            raise ProviderError(f"Gemini: {error.message or error}") from error

        if isinstance(response.parsed, schema):
            return response.parsed

        try:
            return schema.model_validate_json(response.text or "")
        except ValidationError as error:
            raise ProviderError("Gemini вернул ответ не по схеме") from error


class ClaudeProvider:
    name = "claude"
    # только Haiku: запасная модель (Sonnet) дороже в 20 раз, а с проверкой
    # правдоподобия и OCR-первым проходом её выигрыш не окупался
    default_models = ("claude-haiku-5-5", "")

    def __init__(self):
        # совместимый шлюз (например, Inferhold) задаётся своими переменными
        # проекта, а не ANTHROPIC_BASE_URL/ANTHROPIC_AUTH_TOKEN: те часто уже
        # выставлены в окружении инструментов разработчика (Claude Code и
        # т. п.), а load_dotenv не перекрывает существующие переменные —
        # запросы молча уходили бы на чужой адрес
        gateway_url = os.getenv("LLM_CLAUDE_BASE_URL")
        gateway_token = os.getenv("LLM_CLAUDE_AUTH_TOKEN")
        if gateway_url and not gateway_token:
            raise ProviderNotConfigured("Задан LLM_CLAUDE_BASE_URL, но не LLM_CLAUDE_AUTH_TOKEN")
        if not gateway_url and not os.getenv("ANTHROPIC_API_KEY"):
            raise ProviderNotConfigured("Не задан ANTHROPIC_API_KEY")

        import anthropic

        self._anthropic = anthropic
        if gateway_url:
            self._client = anthropic.Anthropic(base_url=gateway_url, auth_token=gateway_token, api_key=None, timeout=45, max_retries=0)
        else:
            self._client = anthropic.Anthropic(timeout=45, max_retries=0)

    def extract(self, *, model, system, prompt, images, schema):
        import base64

        content = [
            {
                "type": "image",
                "source": {
                    "type": "base64",
                    "media_type": image.media_type,
                    "data": base64.standard_b64encode(image.data).decode(),
                },
            }
            for image in images
        ]
        content.append({"type": "text", "text": prompt})

        try:
            response = self._client.messages.parse(
                model=model,
                max_tokens=8000,
                system=system,
                messages=[{"role": "user", "content": content}],
                output_format=schema,
            )
        except ValidationError as error:
            raise ProviderError("Claude вернул ответ не по схеме") from error
        except self._anthropic.APIStatusError as error:
            raise ProviderError(f"Claude: {error.message}") from error
        except self._anthropic.APIConnectionError as error:
            raise ProviderError("Claude: нет соединения с API") from error

        if response.stop_reason == "refusal":
            raise ProviderError("Claude отказался обрабатывать изображение")
        if response.stop_reason == "max_tokens" or response.parsed_output is None:
            raise ProviderError("Claude не закончил ответ")

        return response.parsed_output


class InferholdProvider:
    """Inferhold через OpenAI-совместимый Chat Completions API.

    Общий каталог Inferhold содержит модели, которые не всегда доступны через
    Anthropic Messages API. Chat Completions позволяет использовать тот же ключ
    с доступной моделью и затем проверить JSON нашей Pydantic-схемой.
    """

    name = "inferhold"
    default_models = ("gpt-6.1-terra", "")

    def __init__(self):
        self._token = os.getenv("INFERHOLD_API_KEY")
        if not self._token:
            raise ProviderNotConfigured("Не задан INFERHOLD_API_KEY")

        self._base_url = os.getenv(
            "INFERHOLD_BASE_URL", "https://api.inferhold.com/v1"
        ).rstrip("/")

    def extract(self, *, model, system, prompt, images, schema):
        import base64
        import json
        from urllib.error import HTTPError, URLError
        from urllib.request import Request, urlopen

        content = [
            {
                "type": "image_url",
                "image_url": {
                    "url": (
                        f"data:{image.media_type};base64,"
                        + base64.standard_b64encode(image.data).decode()
                    )
                },
            }
            for image in images
        ]
        content.append({"type": "text", "text": prompt})

        schema_json = json.dumps(schema.model_json_schema(), ensure_ascii=False)
        payload = {
            "model": model,
            "max_tokens": 8000,
            "response_format": {"type": "json_object"},
            "messages": [
                {
                    "role": "system",
                    "content": (
                        system
                        + "\nВерни только один JSON-объект без Markdown. "
                        + "Он должен соответствовать этой JSON Schema:\n"
                        + schema_json
                    ),
                },
                {"role": "user", "content": content},
            ],
        }
        request = Request(
            f"{self._base_url}/chat/completions",
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {self._token}",
                "Content-Type": "application/json",
            },
            method="POST",
        )

        try:
            with urlopen(request, timeout=45) as response:
                response_data = json.load(response)
        except HTTPError as error:
            try:
                error_data = json.loads(error.read().decode("utf-8", errors="replace"))
                message = error_data.get("error", {}).get("message", str(error))
            except (ValueError, AttributeError):
                message = str(error)
            raise ProviderError(f"Inferhold: {message}") from error
        except (URLError, TimeoutError, OSError) as error:
            raise ProviderError("Inferhold: нет соединения с API") from error

        try:
            text = response_data["choices"][0]["message"]["content"]
            return schema.model_validate_json(text)
        except (KeyError, IndexError, TypeError, ValidationError) as error:
            raise ProviderError("Inferhold вернул ответ не по схеме") from error


PROVIDERS = {
    GeminiProvider.name: GeminiProvider,
    ClaudeProvider.name: ClaudeProvider,
    InferholdProvider.name: InferholdProvider,
}


def get_provider(name: str):
    try:
        provider_class = PROVIDERS[name]
    except KeyError as error:
        raise ProviderNotConfigured(f"Неизвестный LLM_PROVIDER: {name}") from error

    return provider_class()


def extract_with_fallback(
    provider,
    *,
    models: tuple[str, str],
    system: str,
    prompt: str,
    images: list[LabelImage],
    schema: type[BaseModel],
    is_acceptable,
) -> tuple[BaseModel, str]:
    """Пробует основную модель, а если ответ не прошёл проверку — запасную."""

    last_error = ProviderError("Модель не вернула пригодный результат")

    for model in models:
        if not model:
            continue

        try:
            result = provider.extract(
                model=model,
                system=system,
                prompt=prompt,
                images=images,
                schema=schema,
            )
        except ProviderNotConfigured:
            raise
        except ProviderError as error:
            last_error = error
            continue

        if is_acceptable(result):
            return result, model

        last_error = ProviderError("Распознанные данные не прошли проверку")

    raise last_error
