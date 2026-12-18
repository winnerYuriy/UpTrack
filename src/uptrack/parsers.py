"""Парсери версій для UpTrack.

Логіка перенесена з app.py проєкту My_parser. Змінено лише джерело
налаштувань (uptrack.sources) і логер.
"""

import json
import logging
import re

import requests
from packaging.version import Version

from .sources import HEADERS, VERSION_PREFIXES

logger = logging.getLogger("uptrack")

# ====================== СКОМПІЛЬОВАНІ REGEX ======================
RE_VERSION_4 = re.compile(r'\d+\.\d+\.\d+\.\d+')
RE_CATALYST  = re.compile(r'15\.2\(7\)E\d+', re.IGNORECASE)
RE_CSS326    = re.compile(r'css326[^0-9v]*v?\s*(\d+\.\d+(?:\.\d+)?)', re.IGNORECASE)


# ====================== ДОПОМІЖНІ ФУНКЦІЇ ======================

def _sort_versions(versions: list[str]) -> list[str]:
    """Сортує список версій від найновішої до найстарішої."""
    try:
        return sorted(versions, key=lambda v: Version(v), reverse=True)
    except Exception:
        try:
            return sorted(
                versions,
                key=lambda v: [int(x) for x in re.split(r'[.\-]', v) if x.isdigit()],
                reverse=True,
            )
        except Exception:
            return versions


def _latest(versions: list[str]) -> str | None:
    """Повертає найновішу версію зі списку або None."""
    sorted_v = _sort_versions(versions)
    return sorted_v[0] if sorted_v else None


# ====================== СПЕЦІАЛІЗОВАНІ ПАРСЕРИ ======================
def extract_fedora_version(html: str) -> list[str]:
    """
    https://endoflife.date/api/v1/products/fedora/ повертає JSON виду:
    {
      "result": {
        "releases": [
          {"name": "44", "isEol": false, ...},
          {"name": "43", ...},
          ...
        ]
      }
    }
    Перший не-EOL реліз у списку — найновіший.
    """
    try:
        data = json.loads(html)
        releases = data.get('result', {}).get('releases', [])
        for release in releases:
            if not release.get('isEol', True):
                version = release.get('name')
                if version:
                    return [str(version)]
    except (json.JSONDecodeError, AttributeError, KeyError) as e:
        logger.warning("⚠️  Fedora: помилка парсингу JSON: %s", e)
    return []

def extract_mikrotik_version(html: str) -> list[str]:
    """
    Сторінка NEWESTa7.stable містить лише рядок виду '7.x.y stable'.
    Повертає першу версію з рядка.
    """
    parts = html.strip().split()
    if parts and re.match(r'^\d+\.\d+\.\d+$', parts[0]):
        return [parts[0]]
    match = re.search(r'(\d+\.\d+\.\d+)', html)
    return [match.group(1)] if match else []


def extract_switchos_version(html: str) -> list[str]:
    """Парсить версію MikroTik SwitchOS зі сторінки завантажень."""
    versions = RE_CSS326.findall(html)
    if not versions:
        # Запасний варіант — шукаємо версії виду 2.x[.y]
        versions = re.findall(r'\b(2\.\d{1,2}(?:\.\d+)?)\b', html)
    versions = list(set(versions))
    return [_latest(versions)] if versions else []


def extract_catalyst1000_version(html: str) -> list[str]:
    """
    Парсить рекомендовану версію IOS для Cisco Catalyst 1000.
    Шукає патерн '15.2(7)EN' де N — ціле число; обирає максимальне N.
    """
    versions = RE_CATALYST.findall(html)

    # Запасний варіант з явною групою
    if not versions:
        for match in re.finditer(r'15\.2\(7\)E(\d+)', html, re.IGNORECASE):
            versions.append(f"15.2(7)E{match.group(1)}")

    versions = list(set(versions))
    if not versions:
        logger.warning("⚠️  Catalyst 1000: версії не знайдено")
        return []

    def _sort_key(v: str) -> int:
        m = re.search(r'E(\d+)', v, re.IGNORECASE)
        return int(m.group(1)) if m else 0

    latest = sorted(versions, key=_sort_key, reverse=True)[0]
    logger.info("🔍 Catalyst 1000 → обрано %s", latest)
    return [latest]

def extract_sg250x_version(html: str) -> list[str]:
    """
    Парсить сторінку release notes Cisco 250 Series.
    Версія міститься у назвах PDF-посилань виду:
    'Software Version 2.5.9.55'
    """
    versions = re.findall(
        r'Software\s+Version\s+(\d+\.\d+\.\d+\.\d+)',
        html,
        re.IGNORECASE,
    )
    versions = list(set(versions))
    if not versions:
        logger.warning("⚠️  SG250X-24P: версії не знайдено")
        return []
    latest = _latest(versions)
    logger.info("🔍 SG250X-24P → обрано %s", latest)
    return [latest] if latest else []

# Grandstream: відповідність префікса імені моделі → префікси версій прошивки
_GRANDSTREAM_VERSION_PREFIXES: dict[str, tuple[str, ...]] = {
    'gxp16': ('1.0.',),
    'gxp21': ('1.0.',),
    'gxw42': ('1.0.',),
}

# Grandstream: відповідність імені моделі → ключове слово у HTML для пошуку контексту
_GRANDSTREAM_MODEL_KEYWORDS: dict[str, str] = {
    'gxp16xx':   'GXP16',
    'gxp2140':   'GXP2140',
    'gxw4216v2': 'GXW4216v2',
    'gxw4216':   'GXW4216',
    'gxw4224v2': 'GXW4224v2',
    'gxw4224':   'GXW4224',
    'gxw4232':   'GXW4232',
    'gxw4248v2': 'GXW4248v2',
    'gxw4248':   'GXW4248',
}


def extract_grandstream_version(html: str, device_name: str) -> list[str]:
    """
    Знаходить версію прошивки Grandstream для конкретної моделі.

    Стратегія:
    1. Шукає HTML-контекст навколо назви моделі (±2000 символів).
    2. Витягує з контексту всі версії формату X.X.X.X.
    3. Фільтрує за відомим префіксом (якщо є).
    """
    if not html:
        return []

    name_lower = device_name.lower()

    # Знаходимо ключове слово для пошуку контексту в HTML
    keyword = _GRANDSTREAM_MODEL_KEYWORDS.get(name_lower, device_name.upper())

    # Шукаємо позицію моделі в HTML та беремо контекст навколо неї
    idx = html.lower().find(keyword.lower())
    if idx != -1:
        context = html[max(0, idx - 200): idx + 2000]
    else:
        # Модель не знайдено явно — парсимо всю сторінку (запасний варіант)
        logger.warning("⚠️  Grandstream: '%s' не знайдено в HTML, парсинг усієї сторінки", device_name)
        context = html

    versions = RE_VERSION_4.findall(context)

    # Фільтрація за префіксом прошивки
    required_prefixes: tuple[str, ...] | None = None
    for key, prefixes in _GRANDSTREAM_VERSION_PREFIXES.items():
        if key in name_lower:
            required_prefixes = prefixes
            break

    if required_prefixes:
        versions = [v for v in versions if v.startswith(required_prefixes)]

    versions = list(set(versions))
    return [_latest(versions)] if versions else []

def extract_cbs220_version(html: str) -> list[str]:
    """
    Крок 1: знаходимо останній PDF з іменем b_cbs220-rn-vX_Y_Z_N.pdf
             на сторінці series.html → поточна відома версія
    Крок 2: HEAD-запитом перевіряємо чи існує PDF для X.Y.Z.(N+1)
             якщо 200 → повертаємо нову версію
             якщо 404 → повертаємо поточну
    """
    filenames = re.findall(
        r'b_cbs220-rn-v(\d+)[_.](\d+)[_.](\d+)[_.](\d+)\.pdf',
        html,
        re.IGNORECASE,
    )
    if not filenames:
        logger.warning("⚠️  CBS220-24P-4G: версії не знайдено в HTML")
        return []

    versions = list({'.'.join(g) for g in filenames})
    current = _latest(versions)
    if not current:
        return []

    # Крок 2: перевіряємо наступну підверсію HEAD-запитом
    parts = current.split('.')
    try:
        next_parts = parts[:]
        next_parts[-1] = str(int(parts[-1]) + 1)
        next_ver = '.'.join(next_parts)
        next_filename = 'v' + next_ver.replace('.', '_')
        next_url = (
            'https://www.cisco.com/c/dam/en/us/td/docs/switches/lan/'
            f'csbss/CBS220/Release-Note/b_cbs220-rn-{next_filename}.pdf'
        )
        resp = requests.head(
            next_url,
            headers=HEADERS,
            timeout=10,
            allow_redirects=True,
        )
        if resp.status_code == 200:
            logger.info("🔍 CBS220-24P-4G → знайдено новіший PDF %s", next_ver)
            return [next_ver]
        else:
            logger.debug(
                "CBS220 HEAD %s → %s, залишаємо %s",
                next_url, resp.status_code, current,
            )
    except requests.exceptions.RequestException as e:
        logger.debug("CBS220 HEAD-запит не вдався: %s", e)

    logger.info("🔍 CBS220-24P-4G → обрано %s", current)
    return [current]


def extract_isr1100_cupertino_version(html: str) -> list[str]:
    """
    Парсить сторінку release notes IOS XE Cupertino 17.9.x.
    У змісті містяться заголовки виду:
      'New and Changed Software Features in Cisco IOS XE 17.9.8'
      'Resolved Bugs in Cisco IOS XE 17.9.7b'
    Витягуємо всі підверсії 17.9.N[суфікс] і обираємо максимальну за N.
    """
    versions = re.findall(
        r'(?:Cisco\s+)?IOS\s+XE\s+(17\.9\.\d+[a-z]*)',
        html,
        re.IGNORECASE,
    )
    versions = list(set(versions))
    if not versions:
        logger.warning("⚠️  ISR1100-Cupertino: версії не знайдено")
        return []

    def _sort_key(v: str) -> tuple[int, str]:
        # Числова частина після 17.9. + суфікс як рядок для sub-versions типу 17.9.7b
        m = re.match(r'17\.9\.(\d+)([a-z]*)', v, re.IGNORECASE)
        if m:
            return int(m.group(1)), m.group(2).lower()
        return 0, ''

    latest = sorted(versions, key=_sort_key, reverse=True)[0]
    logger.info("🔍 ISR1100-Cupertino → обрано %s", latest)
    return [latest]


# ====================== РЕЄСТР ПАРСЕРІВ ======================
# Ключ — підрядок імені джерела (lower). Значення — функція (html) -> list[str].
# Парсери, що потребують device_name, реєструються окремо через is_grandstream().

_PARSER_REGISTRY: dict[str, callable] = {
    'mikrotik':    extract_mikrotik_version,
    'switchos':    extract_switchos_version,
    'catalyst1000': extract_catalyst1000_version,
    'fedora':       extract_fedora_version, 
    'sg250x':       extract_sg250x_version, 
    'cbs220':         extract_cbs220_version,        
    'isr1100':        extract_isr1100_cupertino_version,  
}




def _is_grandstream(name: str) -> bool:
    return name.upper().startswith(('GX', 'GXP', 'GXW'))


# ====================== ЗАГАЛЬНИЙ ПАРСЕР ======================

def extract_versions_generic(html: str, name: str, pattern: str | None) -> list[str]:
    """
    Загальний парсер версій:
    - використовує pattern якщо задано,
    - інакше RE_VERSION_4,
    - після чого фільтрує за VERSION_PREFIXES з settings.py.
    """
    if not html:
        return []

    regex = re.compile(pattern, re.IGNORECASE) if pattern else RE_VERSION_4
    all_versions = regex.findall(html)

    # Фільтрація за префіксами з settings.py
    name_lower = name.lower()
    required_prefixes: tuple[str, ...] | None = None
    for key, prefixes in VERSION_PREFIXES.items():
        if key in name_lower:
            required_prefixes = prefixes
            break

    if required_prefixes:
        all_versions = [v for v in all_versions if v.startswith(required_prefixes)]

    return list(set(all_versions))


# ====================== ГОЛОВНА ФУНКЦІЯ ПОШУКУ ВЕРСІЇ ======================

def find_latest_version(html: str | None, name: str, pattern: str | None) -> str | None:
    """
    Визначає найновішу версію для заданого джерела.
    Порядок пріоритетів:
    1. Grandstream (за іменем моделі)
    2. Спеціалізований парсер з реєстру
    3. Загальний парсер
    """
    if not html:
        return None

    name_lower = name.lower()
    # 1. Grandstream
    if _is_grandstream(name):
        versions = extract_grandstream_version(html, name)
        return versions[0] if versions else None

    # 2. Реєстр спеціалізованих парсерів
    for key, parser_fn in _PARSER_REGISTRY.items():
        if key in name_lower:
            versions = parser_fn(html)
            return versions[0] if versions else None

    # 3. Загальний парсер
    versions = extract_versions_generic(html, name, pattern)
    return _latest(versions)
