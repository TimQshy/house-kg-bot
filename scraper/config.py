"""Настройки бота. Всё, что ты захочешь менять, — здесь."""

import os
from dotenv import load_dotenv

# Читает файл .env и кладёт значения в переменные окружения
load_dotenv()

# --- Telegram ---
TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN", "")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "")

# --- Фильтры: какие объявления тебе интересны ---
# Цена в долларах. None = без ограничения.
MIN_PRICE_USD: int | None = None
MAX_PRICE_USD: int | None = 80_000

# Комнаты. Пустой список = любое количество.
ROOMS: list[int] = [1, 2]

# Города. Пустой список = все. lalafo отдаёт объявления по всей стране,
# так что без этого фильтра прилетит Каракол и Джалал-Абад.
CITIES: list[str] = ["Бишкек"]

# --- Как глубоко копаем ---
# Сколько страниц house.kg читать за один проход (на странице ~10 объявлений)
HOUSE_PAGES = 3
# Сколько объявлений просить у API lalafo за один проход
LALAFO_LIMIT = 40

# Пауза между запросами к сайту, в секундах.
# Не убирай — иначе сайт может забанить по IP.
REQUEST_DELAY = 1.5

# Как часто проверять новые объявления, в секундах (900 = 15 минут)
CHECK_INTERVAL = 900

# Файл базы данных, где бот помнит уже отправленные объявления
DB_PATH = "seen.db"

# Браузерный User-Agent: без него house.kg может отдать пустую страницу
USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"
)


def passes_filters(listing) -> bool:
    """Проверяет, подходит ли объявление под фильтры выше."""
    if MIN_PRICE_USD is not None:
        if listing.price_usd is None or listing.price_usd < MIN_PRICE_USD:
            return False
    if MAX_PRICE_USD is not None:
        if listing.price_usd is None or listing.price_usd > MAX_PRICE_USD:
            return False
    if ROOMS and listing.rooms is not None and listing.rooms not in ROOMS:
        return False
    if CITIES and not any(city in listing.address for city in CITIES):
        return False
    return True
