"""Парсер house.kg.

Сайт отдаёт обычный HTML — значит, качаем страницу через requests
и разбираем тегами через BeautifulSoup.
"""

import re
import time

import requests
from bs4 import BeautifulSoup

from . import config
from .models import Listing

BASE = "https://www.house.kg"
SEARCH_URL = BASE + "/kupit-kvartiru"
SOURCE = "house.kg"


def _digits(text: str) -> int | None:
    """'$ 390 000' -> 390000. Возвращает None, если цифр нет."""
    only = re.sub(r"[^\d]", "", text)
    return int(only) if only else None


def _parse_title(title: str) -> tuple[int | None, float | None]:
    """'4-комн. кв., 137 м2, 1 этаж из 5' -> (4, 137.0)"""
    rooms = None
    area = None
    m = re.search(r"(\d+)\s*-?\s*комн", title)
    if m:
        rooms = int(m.group(1))
    m = re.search(r"([\d.,]+)\s*м2", title)
    if m:
        area = float(m.group(1).replace(",", "."))
    return rooms, area


def _parse_card(card) -> Listing | None:
    """Превращает один блок <div class="listing"> в Listing."""
    link = card.select_one("p.title a")
    if link is None or not link.get("href"):
        return None

    href = link["href"]                     # /details/105005...-88596309
    title = link.get_text(strip=True)
    ad_id = href.rsplit("-", 1)[-1]         # хвост после последнего дефиса

    addr_el = card.select_one(".address")
    address = addr_el.get_text(strip=True) if addr_el else ""

    # В блоке цен два .price: основная цена и цена за м².
    # Берём ту, что внутри .sep.main — это цена за квартиру целиком.
    price_el = card.select_one(".listing-prices-block .sep.main .price")
    price_text = price_el.get_text(strip=True) if price_el else ""
    price_usd = _digits(price_text) if "$" in price_text else None

    rooms, area = _parse_title(title)
    return Listing(
        source=SOURCE,
        ad_id=ad_id,
        url=BASE + href,
        title=title,
        price_usd=price_usd,
        price_text=price_text,
        address=address,
        rooms=rooms,
        area=area,
    )


def fetch(pages: int = config.HOUSE_PAGES) -> list[Listing]:
    """Читает первые `pages` страниц выдачи и возвращает объявления."""
    session = requests.Session()
    session.headers["User-Agent"] = config.USER_AGENT

    results: list[Listing] = []
    for page in range(1, pages + 1):
        try:
            # is_owner=1 — родной фильтр сайта "от собственника". Режет
            # риелторов прямо в выдаче, без захода в каждую карточку.
            resp = session.get(
                SEARCH_URL, params={"page": page, "is_owner": 1}, timeout=30
            )
            resp.raise_for_status()
        except requests.RequestException as e:
            print(f"[house.kg] страница {page} не скачалась: {e}")
            continue

        soup = BeautifulSoup(resp.text, "html.parser")
        cards = soup.select("div.listing")
        if not cards:
            # Пустая страница = дошли до конца выдачи или вёрстка изменилась
            break

        for card in cards:
            listing = _parse_card(card)
            if listing:
                results.append(listing)

        time.sleep(config.REQUEST_DELAY)

    return results
