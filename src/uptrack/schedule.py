"""Розклад автоперевірок і текст сповіщень (без залежності від Flet)."""

from __future__ import annotations

from datetime import datetime, timedelta

from .checker import STATUS_ERROR, STATUS_MISSING, STATUS_NEW, CheckReport

INTERVALS_HOURS = (3, 6, 12, 24)
DEFAULT_INTERVAL_HOURS = 12


def _parse(iso: str | None) -> datetime | None:
    if not iso:
        return None
    try:
        return datetime.fromisoformat(iso)
    except ValueError:
        return None


def next_due(last_check_iso: str | None, interval_hours: int, now: datetime | None = None) -> datetime:
    """Коли наступна автоперевірка. Якщо перевірок ще не було — зараз."""
    now = now or datetime.now()
    last = _parse(last_check_iso)
    if last is None:
        return now
    return last + timedelta(hours=interval_hours)


def is_due(last_check_iso: str | None, interval_hours: int, now: datetime | None = None) -> bool:
    now = now or datetime.now()
    return next_due(last_check_iso, interval_hours, now) <= now


def new_versions_message(report: CheckReport) -> tuple[str, str] | None:
    """(заголовок, текст) сповіщення про нові версії або None, якщо нових немає."""
    new = [r for r in report.results if r.status == STATUS_NEW]
    if not new:
        return None
    title = "Нова версія" if len(new) == 1 else f"Нових версій: {len(new)}"
    parts = [f"{r.display_name} {r.previous} → {r.version}" for r in new[:4]]
    body = ", ".join(parts)
    if len(new) > 4:
        body += f" і ще {len(new) - 4}"
    return title, body


def problems_message(report: CheckReport) -> tuple[str, str] | None:
    bad = [r for r in report.results if r.status in (STATUS_MISSING, STATUS_ERROR)]
    if not bad:
        return None
    title = f"Не вдалося перевірити: {len(bad)}"
    body = ", ".join(r.display_name for r in bad[:5])
    if len(bad) > 5:
        body += f" і ще {len(bad) - 5}"
    return title, body
