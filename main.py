"""Точка входа.

Один «проход» = скачать объявления, отфильтровать, выкинуть уже
виденные, остальное отправить в Telegram.

Сайты разнесены по разным машинам, потому что Cloudflare на lalafo
блокирует IP дата-центров:
    house.kg -> GitHub Actions (круглосуточно, бесплатно)
    lalafo   -> этот Mac (домашний IP, Cloudflare пускает)

Запуск:
    python main.py                              # оба сайта, бесконечный цикл
    python main.py --once --source house        # один проход, только house.kg
    python main.py --once --source lalafo       # один проход, только lalafo
    python main.py --once --dry-run             # ничего не слать, печатать
"""

import argparse
import time

from scraper import config, house_kg, lalafo, telegram
from scraper.storage import Storage

# Ключ командной строки -> модуль-парсер
SOURCES = {
    "house": house_kg,
    "lalafo": lalafo,
}


def collect(source: str) -> list:
    """Собирает объявления с выбранных сайтов в один список."""
    wanted = SOURCES.keys() if source == "all" else [source]

    listings = []
    for name in wanted:
        module = SOURCES[name]
        print(f"[{module.SOURCE}] качаю...")
        got = module.fetch()
        print(f"[{module.SOURCE}] получено {len(got)}")
        listings += got

    return listings


def run_once(storage: Storage, source: str, dry_run: bool = False) -> int:
    """Один проход. Возвращает, сколько объявлений отправлено."""
    # Какие сайты сейчас видят базу впервые. Проверяем ДО того,
    # как что-то в неё запишем.
    first_run = {
        module.SOURCE
        for name, module in SOURCES.items()
        if storage.is_first_run(module.SOURCE)
    }

    listings = collect(source)
    matched = [l for l in listings if config.passes_filters(l)]
    fresh = [l for l in matched if storage.is_new(l)]

    print(f"всего {len(listings)}, подошло под фильтры {len(matched)}, "
          f"новых {len(fresh)}")

    sent = 0
    learned = {}
    for l in fresh:
        if dry_run:
            # В режиме проверки ничего не запоминаем, база остаётся чистой
            print("---\n" + telegram.format_listing(l))
            continue

        if l.source in first_run:
            # Первое знакомство с сайтом: база пустая, и «новым» окажется
            # вообще всё. Молча запоминаем, чтобы не вывалить сотню сообщений.
            storage.mark_seen(l)
            learned[l.source] = learned.get(l.source, 0) + 1
            continue

        if not telegram.send(telegram.format_listing(l)):
            # Не отметили как виденное — попробуем отправить в следующий раз
            continue
        storage.mark_seen(l)
        sent += 1
        time.sleep(0.5)  # лимит Telegram: не больше ~30 сообщений в секунду

    for site, count in learned.items():
        telegram.send(f"✅ Подключён {site}. Запомнил {count} текущих "
                      f"объявлений, дальше присылаю только новые.")

    return sent


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--once", action="store_true",
                        help="один проход вместо бесконечного цикла")
    parser.add_argument("--dry-run", action="store_true",
                        help="печатать в консоль, ничего не отправлять")
    parser.add_argument("--source", default="all",
                        choices=["all", *SOURCES],
                        help="какой сайт проверять (по умолчанию оба)")
    args = parser.parse_args()

    storage = Storage(config.DB_PATH)
    print(f"в базе {storage.count()} объявлений, источник: {args.source}")

    while True:
        try:
            sent = run_once(storage, args.source, dry_run=args.dry_run)
            print(f"отправлено {sent}")
        except Exception as e:
            # Не даём одной ошибке убить бота, который должен работать сутками
            print(f"ошибка в проходе: {e}")

        if args.once:
            break

        print(f"сплю {config.CHECK_INTERVAL} сек")
        time.sleep(config.CHECK_INTERVAL)


if __name__ == "__main__":
    main()
