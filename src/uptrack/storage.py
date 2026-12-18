"""Збереження результатів між запусками.

Замість versions.txt додаток тримає один JSON-файл у власній теці даних:
- versions: останні відомі версії (з ними порівнюється наступна перевірка);
- last_report: результат останньої перевірки для показу на екрані;
- history: журнал знайдених змін версій.

Якщо версію цього разу не знайдено, попередня відома версія зберігається,
тож наступна вдала перевірка все одно покаже зміну.
"""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

from .checker import STATUS_NEW, CheckReport, CheckResult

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
