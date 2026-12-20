"""Проверка адресов в готовом Hermes-бандле, а не только в исходном .env."""
import sys
from zipfile import ZipFile

with ZipFile(sys.argv[1]) as archive:
    bundle = archive.read("assets/index.android.bundle")
for url in (b"https://pets.fufiq.com", b"https://api.fufiq.com/lapa"):
    if url not in bundle:
        raise SystemExit(f"APK: не найден адрес {url.decode()}")
for url in (b"http://127.0.0.1:8000", b"http://localhost:8000"):
    if url in bundle:
        raise SystemExit(f"APK: найден локальный адрес {url.decode()}")
print("APK: основной и запасной API присутствуют; адресов локального бэкенда нет")
