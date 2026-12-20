"""Бесплатное распознавание текста этикетки на сервере (Tesseract, rus+eng).

Проход перед нейросетью: если текст прочитан уверенно и из него разбираются
состав и анализ, Haiku не вызывается. На Android до этого пробует ML Kit
(read-label-text), но он читает только латиницу — русские этикетки и всё,
что он не разобрал, приходят сюда фотографией.

Tesseract и русская модель ставятся в образ (deploy/Containerfile). Если их
нет (например, в локальной разработке), распознавание просто пропускается.
"""

import contextlib
import io
import os
import shutil
import tempfile
import time
from dataclasses import dataclass

try:
    import fcntl
except ImportError:  # windows: межпроцессный flock недоступен
    fcntl = None

try:
    import msvcrt
except ImportError:  # linux: блокировку обеспечивает fcntl
    msvcrt = None

from .llm_providers import LabelImage

# ниже этой средней уверенности по словам текст считается ненадёжным: в цифрах
# анализа ошибка «32%» → «52%» хуже, чем лишний запрос к нейросети
MIN_CONFIDENCE = 75

# tesseract занимает ядро на 1–3 с на фото, а на сервере их два. Если все
# слоты заняты или распознавание не укладывается в бюджет, ждать незачем:
# запрос сразу уходит в нейросеть, а человек не сидит с крутилкой
MAX_CONCURRENT = int(os.getenv("OCR_MAX_CONCURRENT", "1"))
TIME_BUDGET_SECONDS = float(os.getenv("OCR_TIME_BUDGET_SECONDS", "3"))
SLOT_DIR = os.getenv("OCR_SLOT_DIR", tempfile.gettempdir())


@dataclass(frozen=True)
class OcrResult:
    text: str
    confidence: float


def ocr_available() -> bool:
    return shutil.which("tesseract") is not None


@contextlib.contextmanager
def _slot():
    """Неблокирующий слот на весь сервер: flock работает между воркерами
    gunicorn и между потоками (у каждого свой открытый файл).

    В Windows тот же файл блокируется через msvcrt.
    """
    for index in range(MAX_CONCURRENT):
        try:
            handle = open(os.path.join(SLOT_DIR, f"petcare-ocr-slot-{index}"), "a+b")
        except OSError:
            continue
        try:
            if fcntl is not None:
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
            elif msvcrt is not None:
                handle.seek(0, os.SEEK_END)
                if handle.tell() == 0:
                    handle.write(b"\0")
                    handle.flush()
                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                handle.close()
                continue
        except (BlockingIOError, OSError):
            handle.close()
            continue
        try:
            yield True
        finally:
            if fcntl is not None:
                fcntl.flock(handle, fcntl.LOCK_UN)
            elif msvcrt is not None:
                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
            handle.close()
        return
    yield False


def recognize(images: list[LabelImage]) -> OcrResult | None:
    """None — OCR недоступен, занят или не уложился во время: дальше нейросеть."""
    if not ocr_available():
        return None
    with _slot() as acquired:
        if not acquired:
            return None
        try:
            return _recognize(images, deadline=time.monotonic() + TIME_BUDGET_SECONDS)
        except (RuntimeError, OSError):
            # pytesseract бросает RuntimeError по таймауту
            return None


def _recognize(images: list[LabelImage], deadline: float) -> OcrResult | None:
    import pytesseract
    from PIL import Image, ImageOps

    texts = []
    confidences = []
    for image in images:
        picture = ImageOps.exif_transpose(Image.open(io.BytesIO(image.data)))
        picture = ImageOps.grayscale(picture)
        # мелкий шрифт этикетки Tesseract читает заметно лучше после увеличения
        if max(picture.size) < 2000:
            scale = 2000 / max(picture.size)
            picture = picture.resize((round(picture.width * scale), round(picture.height * scale)))
        picture = ImageOps.autocontrast(picture)

        remaining = deadline - time.monotonic()
        if remaining <= 0.5:
            return None
        data = pytesseract.image_to_data(
            picture,
            lang="rus+eng",
            config="--psm 6",
            output_type=pytesseract.Output.DICT,
            timeout=remaining,
        )
        lines: dict[tuple[int, int, int], list[str]] = {}
        for index, word in enumerate(data["text"]):
            confidence = float(data["conf"][index])
            if not word.strip() or confidence < 0:
                continue
            confidences.append(confidence)
            key = (data["block_num"][index], data["par_num"][index], data["line_num"][index])
            lines.setdefault(key, []).append(word)
        texts.append("\n".join(" ".join(words) for _key, words in sorted(lines.items())))

    if not confidences or time.monotonic() > deadline:
        return None
    return OcrResult(text="\n".join(texts), confidence=sum(confidences) / len(confidences))
