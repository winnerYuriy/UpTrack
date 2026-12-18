"""Перевірка всіх джерел: завантаження сторінок, пошук версій, порівняння.

Логіка завантаження перенесена з app.py проєкту My_parser. Відмінності:
- немає запису у файли під час імпорту (на Android поточна тека лише для читання);
- результат повертається як список CheckResult, а не пишеться у versions.txt;
- є колбек прогресу для екрана додатка.
"""

from __future__ import annotations

import logging
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import asdict, dataclass
from datetime import datetime
from typing import Callable

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from .parsers import _is_grandstream, find_latest_version
from .sources import (
    CISCO_DEVICES,
    HEADERS,
    MAX_WORKERS,
    REQUEST_DELAY,
    RETRY_BACKOFF,
    RETRY_STATUS_CODES,
    RETRY_TOTAL,
    SOURCES,
    TIMEOUT,
)

logger = logging.getLogger("uptrack")

ProgressCallback = Callable[[int, int], None]

# Групи для екрана, у порядку показу
GROUP_ORDER = ["Cisco", "Grandstream", "MikroTik", "Програми"]

STATUS_NEW = "new"          # версія змінилась з минулої перевірки
STATUS_SAME = "same"        # версія та сама
STATUS_FIRST = "first"      # перша перевірка цього джерела
STATUS_MISSING = "missing"  # сторінку отримано, але версію не знайдено
STATUS_ERROR = "error"      # сторінку не вдалося завантажити


@dataclass
class CheckResult:
    name: str
    display_name: str
    group: str
    url: str
    version: str | None
    previous: str | None
    status: str
    error: str | None = None

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "CheckResult":
        fields = cls.__dataclass_fields__
        return cls(**{k: data.get(k) for k in fields})


@dataclass
class CheckReport:
    checked_at: str
    results: list[CheckResult]

    @property
    def new_count(self) -> int:
        return sum(1 for r in self.results if r.status == STATUS_NEW)

    @property
    def problem_count(self) -> int:
        return sum(1 for r in self.results if r.status in (STATUS_MISSING, STATUS_ERROR))


def group_of(name: str) -> str:
    low = name.lower()
    if low in CISCO_DEVICES:
        return "Cisco"
    if _is_grandstream(name):
        return "Grandstream"
    if low in ("mikrotik", "switchos", "winbox"):
        return "MikroTik"
    return "Програми"


def display_name_of(name: str) -> str:
    """Як у versions.txt: Cisco-пристрої з префіксом 'Cisco '."""
    return f"Cisco {name}" if name.lower() in CISCO_DEVICES else name


# ====================== HTTP ======================

def build_session() -> requests.Session:
    """Сесія з автоматичним retry для тимчасових помилок."""
    session = requests.Session()
    retry = Retry(
        total=RETRY_TOTAL,
        backoff_factor=RETRY_BACKOFF,
        status_forcelist=RETRY_STATUS_CODES,
        allowed_methods=["GET"],
    )
    session.mount("https://", HTTPAdapter(max_retries=retry))
    session.mount("http://", HTTPAdapter(max_retries=retry))
    return session


def fetch_page(url: str, session: requests.Session) -> tuple[str | None, str | None]:
    """Повертає (html, None) або (None, коротка_причина_помилки)."""
    try:
        logger.info("Завантаження %s", url)
        response = session.get(url, headers=HEADERS, timeout=TIMEOUT)
        response.raise_for_status()
        return response.text, None
    except requests.exceptions.HTTPError as e:
        code = e.response.status_code if e.response is not None else "?"
        logger.error("HTTP-помилка %s: %s", url, e)
        if code in (401, 403):
            return None, f"Сайт відмовив у доступі (HTTP {code})"
        if code == 404:
            return None, "Сторінку не знайдено (HTTP 404)"
        return None, f"Помилка сайту (HTTP {code})"
    except requests.exceptions.Timeout:
        logger.error("Таймаут %s", url)
        return None, "Таймаут"
    except requests.exceptions.ConnectionError as e:
        logger.error("Помилка з'єднання %s: %s", url, e)
        return None, "Немає з'єднання"
    except requests.exceptions.RequestException as e:
        logger.error("Помилка запиту %s: %s", url, e)
        return None, "Помилка запиту"


def fetch_all_pages(
    urls: list[str],
    session: requests.Session,
    on_progress: ProgressCallback | None = None,
) -> dict[str, tuple[str | None, str | None]]:
    """Паралельно завантажує всі унікальні URL."""
    results: dict[str, tuple[str | None, str | None]] = {}
    total = len(urls)
    if on_progress:
        on_progress(0, total)

    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        future_to_url = {executor.submit(fetch_page, url, session): url for url in urls}
        for future in as_completed(future_to_url):
            url = future_to_url[future]
            try:
                results[url] = future.result()
            except Exception as e:  # noqa: BLE001 — будь-яка неочікувана помилка
                logger.error("Неочікувана помилка для %s: %s", url, e)
                results[url] = (None, "Помилка")
            if on_progress:
                on_progress(len(results), total)
            time.sleep(REQUEST_DELAY)

    return results


# ====================== ПЕРЕВІРКА ======================

def check_all(
    previous: dict[str, str] | None = None,
    sources: list[tuple] | None = None,
    session: requests.Session | None = None,
    on_progress: ProgressCallback | None = None,
) -> CheckReport:
    """Перевіряє всі джерела.

    previous — останні відомі версії: {ім'я_в_нижньому_регістрі: версія}.
    """
    previous = previous or {}
    sources = sources if sources is not None else SOURCES
    session = session or build_session()

    unique_urls = list(dict.fromkeys(item[1] for item in sources))
    pages = fetch_all_pages(unique_urls, session, on_progress)

    results: list[CheckResult] = []
    for item in sources:
        name, url = item[0], item[1]
        pattern = item[2] if len(item) > 2 else None
        html, fetch_error = pages.get(url, (None, "Не завантажено"))
        prev = previous.get(name.lower())

        version = find_latest_version(html, name, pattern) if html else None

        if version is None:
            status = STATUS_ERROR if fetch_error else STATUS_MISSING
        elif prev is None:
            status = STATUS_FIRST
        elif prev != version:
            status = STATUS_NEW
        else:
            status = STATUS_SAME

        results.append(
            CheckResult(
                name=name,
                display_name=display_name_of(name),
                group=group_of(name),
                url=url,
                version=version,
                previous=prev,
                status=status,
                error=fetch_error if version is None else None,
            )
        )

    results.sort(key=lambda r: (GROUP_ORDER.index(r.group), r.display_name.lower()))
    return CheckReport(checked_at=datetime.now().isoformat(timespec="seconds"), results=results)


def format_report(report: CheckReport) -> str:
    """Текст у форматі versions.txt з My_parser (для «Поділитися»)."""
    lines = []
    for r in report.results:
        if r.version is None:
            lines.append(f"{r.display_name} - НЕ ЗНАЙДЕНО")
        elif r.status == STATUS_NEW:
            lines.append(
                f"{r.display_name} - {r.previous} -- нова версія ---> {r.display_name} - {r.version}"
            )
        else:
            lines.append(f"{r.display_name} - {r.version}")
    lines.sort(key=str.lower)
    return "\n".join(lines)
