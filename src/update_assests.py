"""Обновляет базу и иконки.  Запуск из корня проекта: python -m src.update_assests"""
import json
import time
import urllib.request

from . import config, database


def download(url):
    """Скачивает содержимое в оперативную память."""
    request = urllib.request.Request(url, headers={"User-Agent": config.USER_AGENT})
    with urllib.request.urlopen(request, timeout=30) as response:
        return response.read()


def fetch_items():
    items = json.loads(download(config.API_URL).decode("utf-8-sig"))["items"]
    if not items:
        raise ValueError("API вернул пустой список, база не изменена")
    return items


def download_icons(items):
    config.ICONS_DIR.mkdir(parents=True, exist_ok=True)
    failed = []
    for icon in sorted({i["icon"] for i in items if i.get("icon")}):
        path = config.ICONS_DIR / f"{icon}.webp"
        if path.exists():
            continue
        try:
            data = download(config.ICON_URL.format(icon))
            if data[:4] != b"RIFF" or data[8:12] != b"WEBP":
                raise ValueError("ответ не похож на WebP")
            temp = path.with_suffix(".part")  # чтобы не оставить обрезанный файл
            temp.write_bytes(data)
            temp.replace(path)
        except Exception as error:
            failed.append(f"{icon}: {error}")
        time.sleep(0.3)  # не нагружаем сервер
    return failed


def main():
    items = fetch_items()
    with database.connect() as db:
        database.save_items(db, items)
    print(f"Предметов в базе обновлено: {len(items)}")
    failed = download_icons(items)
    print(f"Ошибок загрузки иконок: {len(failed)}")
    for line in failed:
        print(" ", line)


if __name__ == "__main__":
    main()
