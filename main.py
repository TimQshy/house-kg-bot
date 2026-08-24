"""Точка входа.

Один «проход» = скачать объявления с обоих сайтов, отфильтровать,
выкинуть уже виденные, остальное отправить в Telegram.

Запуск:
    ./.venv/bin/python main.py            # бесконечный цикл
    ./.venv/bin/python main.py --once     # один проход и выход
    ./.venv/bin/python main.py --dry-run  # ничего не слать, печатать в консоль
"""

import argparse
import time

from scraper import config, house_kg, lalafo, telegram
from scraper.storage import Storage


def collect() -> list:
    """Собирает объявления с обоих сайтов в один список."""
    listings = []

    print("[house.kg] качаю...")
    house = house_kg.fetch()
    print(f"[house.kg] получено {len(house)}")
    listings += house

    print("[lalafo] качаю...")
    lala = lalafo.fetch()
    print(f"[lalafo] получено {len(lala)}")
    listings += lala

    return listings


def run_once(storage: Storage, dry_run: bool = False) -> int:
    """Один проход. Возвращает, сколько новых объявлений найдено."""
    first_run = storage.is_empty()

    listings = collect()
    matched = [l for l in listings if config.passes_filters(l)]
    fresh = [l for l in matched if storage.is_new(l)]

    print(f"всего {len(listings)}, подошло под фильтры {len(matched)}, "
          f"новых {len(fresh)}")

    if first_run and not dry_run:
        # На первом запуске база пустая, и «новым» окажется вообще всё.
        # Не заваливаем себя сотней сообщений — просто запоминаем.
        for l in fresh:
            storage.mark_seen(l)
        telegram.send(
            f"✅ Бот запущен. Запомнил {len(fresh)} текущих объявлений.\n"
            f"Дальше буду присылать только новые."
        )
        return 0

    for l in fresh:
        text = telegram.format_listing(l)
        if dry_run:
            # В режиме проверки ничего не запоминаем, чтобы база осталась чистой
            print("---\n" + text)
            continue
        if not telegram.send(text):
            # Не отметили как виденное — попробуем отправить в следующий раз
            continue
        time.sleep(0.5)  # лимит Telegram: не больше ~30 сообщений в секунду
        storage.mark_seen(l)

    return len(fresh)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--once", action="store_true",
                        help="один проход вместо бесконечного цикла")
    parser.add_argument("--dry-run", action="store_true",
                        help="печатать в консоль, ничего не отправлять")
    args = parser.parse_args()

    storage = Storage(config.DB_PATH)
    print(f"в базе {storage.count()} объявлений")

    while True:
        try:
            found = run_once(storage, dry_run=args.dry_run)
            print(f"отправлено {found}")
        except Exception as e:
            # Не даём одной ошибке убить бота, который должен работать сутками
            print(f"ошибка в проходе: {e}")

        if args.once:
            break

        print(f"сплю {config.CHECK_INTERVAL} сек")
        time.sleep(config.CHECK_INTERVAL)


if __name__ == "__main__":
    main()
