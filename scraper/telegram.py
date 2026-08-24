"""Отправка сообщений в Telegram.

Отдельная библиотека не нужна: Bot API — это обычные HTTP-запросы.
Дёргаем метод sendMessage у api.telegram.org.
"""

import html

import requests

from . import config

API = "https://api.telegram.org/bot{token}/{method}"


def _escape(text: str) -> str:
    """Экранирует <, >, & — иначе Telegram сломается на parse_mode=HTML."""
    return html.escape(text or "")


def format_listing(listing) -> str:
    """Собирает красивое сообщение из объявления."""
    price = listing.price_text or "цена не указана"
    lines = [
        f"🏠 <b>{_escape(listing.title)}</b>",
        f"💵 {_escape(price)}",
        f"📍 {_escape(listing.address)}",
        f"🔗 {listing.url}",
        f"<i>{listing.source}</i>",
    ]
    return "\n".join(lines)


def send(text: str) -> bool:
    """Отправляет одно сообщение. True, если Telegram принял."""
    if not config.TELEGRAM_TOKEN or not config.TELEGRAM_CHAT_ID:
        print("[telegram] нет TELEGRAM_TOKEN / TELEGRAM_CHAT_ID в .env")
        return False

    url = API.format(token=config.TELEGRAM_TOKEN, method="sendMessage")
    payload = {
        "chat_id": config.TELEGRAM_CHAT_ID,
        "text": text,
        "parse_mode": "HTML",
        "disable_web_page_preview": False,
    }
    try:
        resp = requests.post(url, json=payload, timeout=20)
        if resp.status_code != 200:
            print(f"[telegram] ошибка {resp.status_code}: {resp.text[:200]}")
            return False
        return True
    except requests.RequestException as e:
        print(f"[telegram] не отправилось: {e}")
        return False
