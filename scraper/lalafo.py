"""Парсер lalafo.kg.

Здесь HTML не нужен: у сайта есть открытый JSON API, тот же самый,
которым пользуется их собственный фронтенд. Это надёжнее парсинга
вёрстки — JSON меняется реже, чем классы в HTML.

Обязательные заголовки: country-id (12 = Кыргызстан) и language,
без них API отвечает ошибкой.
"""

import time

import requests

from . import config
from .models import Listing

BASE = "https://lalafo.kg"
# Куда реально уходят запросы: на сам сайт или на наш Cloudflare Worker.
# BASE при этом остаётся настоящим — ссылки в объявлениях должны вести
# на lalafo, а не на адрес воркера.
ORIGIN = config.LALAFO_PROXY_BASE or BASE
API = ORIGIN + "/api/search/v3/feed/search"
# Страница, которую «открывает браузер» перед запросом к API.
# Нужна, чтобы получить cookie и выглядеть как настоящий посетитель.
WARMUP_URL = ORIGIN + "/bishkek/kvartiry/prodazha-kvartir"
SOURCE = "lalafo"
CATEGORY_SALE_APARTMENTS = 2046  # "Продажа квартир"

# Курс нужен, потому что часть объявлений в сомах, а фильтр у нас в долларах.
KGS_PER_USD = 87.0


def _to_usd(price, currency: str) -> int | None:
    if price is None:
        return None
    if currency == "USD":
        return int(price)
    if currency == "KGS":
        return int(price / KGS_PER_USD)
    return None


def _parse_item(item: dict) -> Listing:
    """Один элемент JSON -> Listing."""
    title = item.get("title") or ""
    price = item.get("price")
    currency = item.get("currency") or ""

    # Комнаты и площадь лежат прямо в заголовке: "2 комнаты, 68 м², ..."
    rooms = None
    area = None
    parts = title.split(",")
    if parts and "комн" in parts[0]:
        digits = "".join(c for c in parts[0] if c.isdigit())
        rooms = int(digits) if digits else None
    for part in parts:
        if "м²" in part:
            num = part.replace("м²", "").strip().replace(",", ".")
            try:
                area = float(num)
            except ValueError:
                pass
            break

    # Район обычно приходит отдельным параметром
    address = item.get("city") or ""
    for p in item.get("params") or []:
        if "Район" in (p.get("name") or ""):
            address = f"{address}, {p.get('value')}"
            break

    # Имя продавца лежит прямо в фиде — доп. запрос на объявление не нужен.
    # У агентств тут обычно название компании, а не человека.
    user = item.get("user") or {}
    seller = user.get("company_name") or user.get("username") or ""

    return Listing(
        source=SOURCE,
        ad_id=str(item.get("id")),
        url=BASE + (item.get("url") or ""),
        title=title,
        price_usd=_to_usd(price, currency),
        price_text=f"{price:,} {currency}".replace(",", " ") if price else "",
        address=address,
        rooms=rooms,
        area=area,
        seller=seller,
    )


def _make_session() -> requests.Session:
    """Готовит сессию: браузерные заголовки + cookie с обычной страницы.

    Без этого lalafo отвечает 403, если запрос идёт не с домашнего IP,
    а из дата-центра (например, с серверов GitHub Actions).
    """
    session = requests.Session()
    if config.LALAFO_PROXY_KEY:
        session.headers["x-proxy-key"] = config.LALAFO_PROXY_KEY
    session.headers.update({
        "User-Agent": config.USER_AGENT,
        "accept": "application/json, text/plain, */*",
        "accept-language": "ru-RU,ru;q=0.9,en-US;q=0.8,en;q=0.7",
        "origin": BASE,
        "referer": BASE + "/bishkek/kvartiry/prodazha-kvartir",
        "country-id": "12",
        "language": "ru_RU",
        "device": "pc",
        "experiment": "novalue",
        "sec-fetch-dest": "empty",
        "sec-fetch-mode": "cors",
        "sec-fetch-site": "same-origin",
    })
    try:
        session.get(
            WARMUP_URL,
            headers={"accept": "text/html,application/xhtml+xml,*/*;q=0.8",
                     "sec-fetch-dest": "document",
                     "sec-fetch-mode": "navigate",
                     "sec-fetch-site": "none"},
            timeout=30,
        )
    except requests.RequestException as e:
        print(f"[lalafo] прогрев не удался, пробуем без него: {e}")
    return session


def fetch(limit: int = config.LALAFO_LIMIT) -> list[Listing]:
    """Забирает свежие объявления о продаже квартир."""
    session = _make_session()
    params = {
        "category_id": CATEGORY_SALE_APARTMENTS,
        "expand": "url",
        "sort_by": "newest",
        "per-page": 20,
        "page": 1,
    }

    results: list[Listing] = []
    while len(results) < limit:
        try:
            resp = session.get(API, params=params, timeout=30)
            resp.raise_for_status()
            data = resp.json()
        except (requests.RequestException, ValueError) as e:
            print(f"[lalafo] страница {params['page']} не скачалась: {e}")
            break

        items = data.get("items") or []
        if not items:
            break

        results.extend(_parse_item(it) for it in items)

        params["page"] += 1
        time.sleep(config.REQUEST_DELAY)

    return results[:limit]
