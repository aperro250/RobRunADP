"""Проверка инвентаря по таблице отслеживания."""
from collections import Counter


def find_missing(wanted, found_slugs):
    """wanted: {slug: сколько нужно}. Возвращает {slug: сколько не хватает}."""
    found = Counter(found_slugs)
    return {slug: n - found[slug] for slug, n in wanted.items() if found[slug] < n}
