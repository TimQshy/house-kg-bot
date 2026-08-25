"""Одна общая структура для объявления с любого сайта.

Оба сайта отдают данные по-разному (house.kg — HTML, lalafo — JSON),
поэтому каждый парсер приводит своё объявление к этому виду.
Дальше весь остальной код работает только с Listing и не знает,
откуда он пришёл.
"""

from dataclasses import dataclass


@dataclass
class Listing:
    source: str          # "house.kg" или "lalafo"
    ad_id: str           # id объявления внутри своего сайта
    url: str             # полная ссылка
    title: str           # заголовок ("2-комн. кв., 68 м2, 10 этаж")
    price_usd: int | None  # цена в долларах, None если не смогли распарсить
    price_text: str      # цена как её показывает сайт ("$ 390 000")
    address: str         # район / адрес
    rooms: int | None    # количество комнат
    area: float | None   # площадь в м²
    seller: str = ""     # имя продавца / название агентства, если сайт его отдаёт

    @property
    def key(self) -> str:
        """Уникальный ключ объявления в базе. house.kg и lalafo могут
        иметь одинаковые числовые id, поэтому склеиваем с источником."""
        return f"{self.source}:{self.ad_id}"
