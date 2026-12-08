"""HTML -> первинні записи (без читання файлів і аналізу чисел)"""

from bs4 import BeautifulSoup
from bs4.element import Tag

RAW_COLUMNS = [
    "source_file",
    "card_index",
    "record_id",
    "observed_at",
    "group",
    "x",
    "y",
]
CARD_SELECTOR = "main#measurements article.measurement"


class PageStructureError(Exception):
    """На сторінці немає контейнера або карток."""


def _field_text(card: Tag, selector: str) -> str:
    element = card.select_one(selector)
    return "" if element is None else element.get_text(" ", strip=True)


def _attribute(element: Tag | None, name: str) -> str:
    value = "" if element is None else element.get(name)
    return value.strip() if isinstance(value, str) else ""


def parse_page(html: str, source_file: str) -> list[dict]:
    """Повертає по одному словнику на картку; x та y лишаються рядками."""
    soup = BeautifulSoup(html, "html.parser")
    if soup.select_one("main#measurements") is None:
        raise PageStructureError("немає контейнера main#measurements")
    cards = soup.select(CARD_SELECTOR)
    if not cards:
        raise PageStructureError("у контейнері немає карток article.measurement")
    return [
        {
            "source_file": source_file,
            "card_index": index,
            "record_id": _attribute(card, "data-id"),
            "observed_at": _attribute(card.select_one("time"), "datetime"),
            "group": _field_text(card, ".group"),
            "x": _field_text(card, ".x"),
            "y": _field_text(card, ".y"),
        }
        for index, card in enumerate(cards, start=1)
    ]
