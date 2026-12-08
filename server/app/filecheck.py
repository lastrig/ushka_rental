"""Проверка загружаемых файлов на нужные типы"""
from urllib.parse import quote

SCAN_MAX_BYTES = 10 * 1024 * 1024

SIGNATURES = {
    "application/pdf": lambda d: d.startswith(b"%PDF-"),
    "image/jpeg": lambda d: d.startswith(b"\xff\xd8\xff"),
    "image/png": lambda d: d.startswith(b"\x89PNG\r\n\x1a\n"),
    "image/webp": lambda d: d[:4] == b"RIFF" and d[8:12] == b"WEBP",
}


def content_disposition(filename: str) -> str:
    return f"inline; filename*=UTF-8''{quote(filename)}"
