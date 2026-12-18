"""Запуск перевірки з консолі: python -m uptrack [--data DIR]

Друкує звіт у форматі versions.txt. Зручно для перевірки ядра без екрана.
"""

import argparse
import logging
import sys

from .checker import check_all, format_report
from .storage import Store


def main() -> int:
    ap = argparse.ArgumentParser(prog="uptrack")
    ap.add_argument("--data", help="тека для uptrack.json (за замовчуванням ~/.local/share/uptrack)")
    ap.add_argument("--no-save", action="store_true", help="не зберігати результат")
    ap.add_argument("-v", "--verbose", action="store_true")
    args = ap.parse_args()

    logging.basicConfig(
        level=logging.INFO if args.verbose else logging.WARNING,
        format="%(asctime)s [%(levelname)s] %(message)s",
    )
    store = Store(args.data)
    report = check_all(
        previous=store.versions,
        on_progress=lambda d, t: print(f"\r{d}/{t} сайтів", end="", file=sys.stderr),
    )
    print(file=sys.stderr)
    if not args.no_save:
        store.apply(report)
    print(format_report(report))
    found = sum(1 for r in report.results if r.version)
    print(f"\nЗнайдено {found} з {len(report.results)}, нових: {report.new_count}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
