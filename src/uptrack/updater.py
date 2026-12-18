"""Перевірка нових версій самого UpTrack через GitHub Releases.

Кожна збірка в GitHub Actions публікує реліз з тегом build-N і файлами
UpTrack-<версія>-<abi>.apk. Додаток порівнює свій номер збірки (BUILD
з _build.py, його пише CI) з найбільшим N серед релізів.
"""

from __future__ import annotations

import platform
import re
from dataclasses import dataclass

import requests

from .sources import HEADERS

try:
    from ._build import BUILD, VERSION
except ImportError:  # локальний запуск без CI
    from . import __version__ as VERSION

    BUILD = 0

# Де шукати релізи. Для перевірки без входу в GitHub репозиторій має бути публічним.
UPDATE_REPO = "winnerYuriy/UpTrack"
API_URL = f"https://api.github.com/repos/{UPDATE_REPO}/releases?per_page=20"
RELEASES_PAGE = f"https://github.com/{UPDATE_REPO}/releases"

_TAG = re.compile(r"^build-(\d+)$")


@dataclass
class UpdateInfo:
    build: int
    version: str          # з назви релізу, наприклад "0.2.7"
    apk_url: str | None   # файл під архітектуру цього пристрою
    page_url: str
    notes: str


class UpdateError(Exception):
    pass


def device_abi() -> str:
    m = platform.machine().lower()
    if m in ("aarch64", "arm64", "armv8l", "armv8"):
        return "arm64-v8a"
    if m.startswith("arm"):
        return "armeabi-v7a"
    return "arm64-v8a"


def pick_latest(releases: list[dict], abi: str) -> UpdateInfo | None:
    best: tuple[int, dict] | None = None
    for rel in releases:
        if rel.get("draft"):
            continue
        m = _TAG.match(rel.get("tag_name") or "")
        if not m:
            continue
        n = int(m.group(1))
        if best is None or n > best[0]:
            best = (n, rel)
    if best is None:
        return None
    n, rel = best
    apks = [a for a in rel.get("assets") or [] if str(a.get("name", "")).endswith(".apk")]
    apk = next((a for a in apks if abi in a["name"]), apks[0] if apks else None)
    title = rel.get("name") or ""
    vm = re.search(r"(\d+\.\d+\.\d+)", title)
    return UpdateInfo(
        build=n,
        version=vm.group(1) if vm else str(n),
        apk_url=apk.get("browser_download_url") if apk else None,
        page_url=rel.get("html_url") or RELEASES_PAGE,
        notes=(rel.get("body") or "").strip(),
    )


def check_for_update(current_build: int = BUILD, session=None, timeout: int = 15) -> UpdateInfo | None:
    """Повертає UpdateInfo, якщо є новіша збірка, інакше None.

    Кидає UpdateError, якщо релізи недоступні.
    """
    s = session or requests
    try:
        r = s.get(API_URL, headers={**HEADERS, "Accept": "application/vnd.github+json"},
                  timeout=timeout)
    except requests.exceptions.RequestException as e:
        raise UpdateError("Немає з'єднання з GitHub") from e
    if r.status_code == 404:
        raise UpdateError("Релізи недоступні: репозиторій UpTrack приватний")
    if r.status_code == 403:
        raise UpdateError("GitHub тимчасово обмежив запити, спробуйте пізніше")
    if r.status_code != 200:
        raise UpdateError(f"GitHub відповів помилкою (HTTP {r.status_code})")
    info = pick_latest(r.json(), device_abi())
    if info and info.build > current_build:
        return info
    return None
