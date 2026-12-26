"""Тексты интерфейса: русский и английский."""
LANGS = {"ru": "Русский", "en": "English"}
current = "ru"

TEXT = {
    "new": ("+ Новая", "+ New"),
    "edit": ("Редактировать", "Edit"),
    "start": ("▶  Запустить", "▶  Start"),
    "stop": ("■  Остановить", "■  Stop"),
    "pick_tables": ("Отметьте таблицы для отслеживания", "Check the tables to track"),
    "pick_window": ("Выберите окно игры", "Select the game window"),
    "test_path": ("Тестовое изображение или папка", "Test image or folder"),
    "found": ("Найден: {} ×{} (таблицы: {})", "Found: {} ×{} (tables: {})"),
    "no_frame": ("Окно не найдено или свёрнуто", "Window not found or minimized"),
    "black_frame": ("Чёрный кадр: этот способ захвата не подходит для окна",
                    "Black frame: this capture method does not work for the window"),
    "scan": ("Проверка {:.2f} с, находок: {}", "Scan {:.2f}s, hits: {}"),
    "scan_error": ("Ошибка проверки: {}", "Scan error: {}"),
    "update": ("↻  Обновить", "↻  Update"),
    "settings": ("Настройки", "Settings"),
    "language": ("Язык", "Language"),
    "quality": ("Качество поиска", "Search quality"),
    "q_fast": ("Быстро (кадр до 1280 px)", "Fast (frame up to 1280 px)"),
    "q_half": ("Средне (кадр ×0.5)", "Medium (frame ×0.5)"),
    "q_native": ("Максимум (исходный размер, медленнее)", "Maximum (native size, slower)"),
    "overlay": ("Подсветка поверх игры", "Highlight over the game"),
    "game_window": ("Окно игры", "Game window"),
    "debug": ("Режим отладки", "Debug mode"),
    "done": ("Готово", "Done"),
    "no_items": ("Нет предметов", "No items"),
    "not_found": ("Ничего не найдено", "Nothing found"),
    "hint": ("ЛКМ: добавить · ПКМ: убрать", "Left click: add · Right click: remove"),
    "search": ("Поиск", "Search"),
    "table_name": ("Название таблицы", "Table name"),
    "rarity": ("Редкость", "Rarity"),
    "save": ("Сохранить", "Save"),
    "editor": ("Редактор таблиц", "Table editor"),
    "not_saved": ("Не сохранено", "Not saved"),
    "empty_name": ("Введите название таблицы", "Enter a table name"),
    "open_failed": ("Таблица не открылась", "Could not open the table"),
    "service": ("Сервис", "Service"),
    "service_stub": ("Пока не подключён", "Not connected yet"),
    "updating": ("Загрузка данных…", "Downloading data…"),
    "cancel": ("Отмена", "Cancel"),
    "update_failed": ("Не удалось обновить данные", "Update failed"),
    "icons_failed": ("Не скачано иконок: {}", "Icons not downloaded: {}"),
}
RARITIES = {
    1: ("Обычная", "Common"), 2: ("Необычная", "Uncommon"), 3: ("Редкая", "Rare"),
    4: ("Эпическая", "Epic"), 5: ("Легендарная", "Legendary"), 6: ("Мифическая", "Mythic"),
}
TYPES_RU = {
    "Alcohol & Tobacco": "Алкоголь и табак", "Ammo": "Патроны", "Armor": "Броня",
    "Assault Rifle": "Штурмовые винтовки", "Bag": "Сумки", "Car": "Автомобили",
    "Car Parts": "Автозапчасти", "Car Upgrade": "Улучшения авто", "Cargo Sheet": "Грузовые листы",
    "Cash": "Наличные", "Casino Chip": "Фишки казино", "Collectible": "Коллекционные",
    "Drugs": "Наркотики", "Electronics": "Электроника", "Evidence": "Улики",
    "Furniture": "Мебель", "Gear": "Снаряжение", "Goods": "Товары", "Grenade": "Гранаты",
    "Helicopter": "Вертолёты", "Jewellery": "Ювелирные изделия", "Key": "Ключи",
    "Medical Goods": "Медицинские товары", "Medicine": "Лекарства", "Pistol": "Пистолеты",
    "SMG": "Пистолеты-пулемёты", "Security & Raids": "Охрана и рейды", "Shotgun": "Дробовики",
    "Structure": "Постройки", "Tool": "Инструменты", "Workbench Upgrade": "Улучшения верстака",
}


def tr(key, *args):
    ru, en = TEXT[key]
    return (ru if current == "ru" else en).format(*args)


def rarity_name(value):
    names = RARITIES.get(value, (str(value), str(value)))
    return names[0] if current == "ru" else names[1]


def type_name(kind):
    return TYPES_RU.get(kind, kind) if current == "ru" else kind
