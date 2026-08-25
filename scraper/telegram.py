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
    ]
    if listing.seller:
        lines.append(f"👤 {_escape(listing.seller)}")
    lines += [
        f"🔗 {listing.url}",
        f"<i>{listing.source}</i>",
    ]
    return "\n".join(lines)


def _send_to(chat_id: str, text: str) -> bool:
    """Отправляет сообщение одному адресату."""
    url = API.format(token=config.TELEGRAM_TOKEN, method="sendMessage")
    payload = {
        "chat_id": chat_id,
        "text": text,
        "parse_mode": "HTML",
        "disable_web_page_preview": False,
    }
    try:
        resp = requests.post(url, json=payload, timeout=20)
        if resp.status_code != 200:
            print(f"[telegram] {chat_id}: ошибка {resp.status_code}: {resp.text[:200]}")
            return False
        return True
    except requests.RequestException as e:
        print(f"[telegram] {chat_id}: не отправилось: {e}")
        return False


def send(text: str) -> bool:
    """Шлёт сообщение всем chat_id из настроек.

    True, если приняли хотя бы у одного. Иначе объявление не попадёт
    в базу и уйдёт снова на следующем проходе — а если один из адресатов
    сломан навсегда (не нажал /start у бота), остальные получали бы
    одно и то же по кругу.
    """
    if not config.TELEGRAM_TOKEN or not config.TELEGRAM_CHAT_IDS:
        print("[telegram] нет TELEGRAM_TOKEN / TELEGRAM_CHAT_ID в .env")
        return False

    results = [_send_to(chat_id, text) for chat_id in config.TELEGRAM_CHAT_IDS]
    return any(results)
