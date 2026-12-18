"""Збереження результатів між запусками.

Замість versions.txt додаток тримає один JSON-файл у власній теці даних:
- versions: останні відомі версії (з ними порівнюється наступна перевірка);
- last_report: результат останньої перевірки для показу на екрані;
- history: журнал знайдених змін версій;
- sources: список джерел, який можна редагувати в додатку
  (None — стандартний список з sources.py);
- settings: налаштування автоперевірки.

Якщо версію цього разу не знайдено, попередня відома версія зберігається,
тож наступна вдала перевірка все одно покаже зміну.
"""

from __future__ import annotations

import json
import os
import re
import tempfile
from pathlib import Path

from .checker import STATUS_NEW, CheckReport, CheckResult
from .schedule import DEFAULT_INTERVAL_HOURS, INTERVALS_HOURS
from .sources import SOURCES

DEFAULT_SETTINGS = {
    "auto_check": False,
    "interval_hours": DEFAULT_INTERVAL_HOURS,
    "notify_problems": False,
    "check_updates": True,
}


def default_sources() -> list[dict]:
    return [
        {"name": s[0], "url": s[1], "pattern": s[2] if len(s) > 2 else None, "enabled": True}
        for s in SOURCES
    ]


def validate_source(name: str, url: str, pattern: str | None, others: list[str]) -> str | None:
    """Повертає текст помилки або None, якщо джерело правильне.

    others — імена інших джерел (для перевірки на повтор).
    """
    name = (name or "").strip()
    url = (url or "").strip()
    if not name:
        return "Вкажіть назву"
    if " - " in name or "--->" in name:
        return "Назва не може містити « - » чи «--->»"
    if name.lower() in {o.lower() for o in others}:
        return "Джерело з такою назвою вже є"
    if not re.match(r"^https?://[^\s/]+\.[^\s]+$", url):
        return "Адреса має починатися з http:// або https://"
    if pattern:
        try:
            rx = re.compile(pattern)
        except re.error as e:
            return f"Помилка в шаблоні: {e}"
        if rx.groups > 1:
            return "У шаблоні має бути не більше однієї групи в дужках"
    return None

HISTORY_LIMIT = 300
FILE_NAME = "uptrack.json"


def default_data_dir() -> Path:
    """Тека даних: на Android її задає Flet через FLET_APP_STORAGE_DATA."""
    env = os.environ.get("FLET_APP_STORAGE_DATA")
    if env:
        return Path(env)
    base = os.environ.get("XDG_DATA_HOME") or os.path.join(Path.home(), ".local", "share")
    return Path(base) / "uptrack"


class Store:
    def __init__(self, data_dir: Path | str | None = None):
        self.dir = Path(data_dir) if data_dir else default_data_dir()
        self.path = self.dir / FILE_NAME
        self.versions: dict[str, str] = {}
        self.last_report: CheckReport | None = None
        self.history: list[dict] = []
        self.custom_sources: list[dict] | None = None
        self.settings: dict = dict(DEFAULT_SETTINGS)
        self.load()

    def load(self) -> None:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return
        except (OSError, ValueError):
            # Пошкоджений файл не повинен ламати запуск — починаємо з нуля
            return
        self.versions = {str(k): str(v) for k, v in (data.get("versions") or {}).items()}
        self.history = list(data.get("history") or [])
        src = data.get("sources")
        if isinstance(src, list):
            self.custom_sources = [
                {
                    "name": str(x.get("name", "")),
                    "url": str(x.get("url", "")),
                    "pattern": x.get("pattern") or None,
                    "enabled": bool(x.get("enabled", True)),
                }
                for x in src
                if isinstance(x, dict) and x.get("name") and x.get("url")
            ]
        st = data.get("settings")
        if isinstance(st, dict):
            self.settings.update({k: st[k] for k in DEFAULT_SETTINGS if k in st})
            if self.settings["interval_hours"] not in INTERVALS_HOURS:
                self.settings["interval_hours"] = DEFAULT_INTERVAL_HOURS
        rep = data.get("last_report")
        if rep:
            self.last_report = CheckReport(
                checked_at=rep.get("checked_at", ""),
                results=[CheckResult.from_dict(r) for r in rep.get("results", [])],
            )

    def save(self) -> None:
        self.dir.mkdir(parents=True, exist_ok=True)
        data = {
            "versions": self.versions,
            "history": self.history[-HISTORY_LIMIT:],
            "sources": self.custom_sources,
            "settings": self.settings,
            "last_report": None
            if self.last_report is None
            else {
                "checked_at": self.last_report.checked_at,
                "results": [r.to_dict() for r in self.last_report.results],
            },
        }
        # Атомарний запис: спершу тимчасовий файл, потім заміна
        fd, tmp = tempfile.mkstemp(dir=self.dir, prefix=".uptrack-", suffix=".json")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=1)
            os.replace(tmp, self.path)
        except BaseException:
            try:
                os.unlink(tmp)
            except OSError:
                pass
            raise

    def apply(self, report: CheckReport) -> None:
        """Запам'ятовує результат перевірки і дописує зміни в історію."""
        for r in report.results:
            if r.version:
                self.versions[r.name.lower()] = r.version
            if r.status == STATUS_NEW:
                self.history.append(
                    {
                        "date": report.checked_at,
                        "name": r.display_name,
                        "old": r.previous,
                        "new": r.version,
                    }
                )
        self.history = self.history[-HISTORY_LIMIT:]
        self.last_report = report
        self.save()

    # ---------- джерела ----------

    @property
    def sources(self) -> list[dict]:
        """Усі джерела (з вимкненими), у порядку показу."""
        return self.custom_sources if self.custom_sources is not None else default_sources()

    def enabled_sources(self) -> list[tuple]:
        """Увімкнені джерела у форматі SOURCES для check_all."""
        return [(s["name"], s["url"], s["pattern"]) for s in self.sources if s.get("enabled", True)]

    def set_sources(self, sources: list[dict]) -> None:
        self.custom_sources = [dict(s) for s in sources]
        self.save()

    def reset_sources(self) -> None:
        self.custom_sources = None
        self.save()

    def update_settings(self, **changes) -> None:
        for k, v in changes.items():
            if k in DEFAULT_SETTINGS:
                self.settings[k] = v
        self.save()

    def import_versions_txt(self, text: str) -> int:
        """Бере відомі версії з versions.txt My_parser (обидва формати рядків).

        Повертає кількість прочитаних записів.
        """
        import re

        count = 0
        for line in text.splitlines():
            line = line.strip()
            if not line:
                continue
            if "--->" in line:
                line = line.split("--->")[-1].strip()
            line = re.sub(r"^Cisco\s+", "", line, flags=re.IGNORECASE)
            if " - " not in line:
                continue
            name, ver = (p.strip() for p in line.split(" - ", 1))
            if not name or not ver or ver == "НЕ ЗНАЙДЕНО":
                continue
            self.versions[name.lower()] = ver
            count += 1
        self.save()
        return count
