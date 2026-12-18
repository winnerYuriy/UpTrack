"""Конфігурація джерел і HTTP для UpTrack.

Перенесено з settings.py проєкту My_parser без змін.
"""

# ====================== HTTP ======================
HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
}
TIMEOUT = 30

# ====================== RETRY ======================
RETRY_TOTAL        = 3
RETRY_BACKOFF      = 1
RETRY_STATUS_CODES = [429, 500, 502, 503, 504]

# ====================== ПАРАЛЕЛЬНІСТЬ ======================
MAX_WORKERS        = 5
REQUEST_DELAY      = 0.3   # секунди між запитами (rate-limit)

# ====================== CISCO ПРИСТРОЇ (для префіксу у звіті) ======================
CISCO_DEVICES = {
    'catalyst1000',
    'sg250x-24p',
    'cbs220-24p-4g',
    'isr1100-cupertino',
}

# ====================== ФІЛЬТРИ ПРЕФІКСІВ ВЕРСІЙ ======================
# Якщо ім'я джерела (lower) містить ключ — залишаємо лише версії з цими префіксами
VERSION_PREFIXES: dict[str, tuple[str, ...]] = {
    'putty':      ('0.', '1.'),
    'keepass':    ('2.',),
    'php':        ('8.',),
    'python':     ('3.',),
    'virtualbox': ('7.',),
    'zabbix':     ('7.',),
    'proxmox':    ('9.',),
    'mikrotik':   ('7.',),
    'winbox':     ('3.', '4.'),
}

# ====================== ДЖЕРЕЛА ======================
# Формат: (name, url, pattern_or_None)
#   pattern = None  → використовується спеціалізований парсер або RE_VERSION_4
SOURCES: list[tuple[str, str, str | None]] = [

    # ---------- Grandstream ----------
    ('GXP16XX',   'https://www.grandstream.com/support/firmware', None),
    ('GXP2140',   'https://www.grandstream.com/support/firmware', None),
    ('GXW4216',   'https://www.grandstream.com/support/firmware', None),
    ('GXW4216v2', 'https://www.grandstream.com/support/firmware', None),
    ('GXW4224',   'https://www.grandstream.com/support/firmware', None),
    ('GXW4224v2', 'https://www.grandstream.com/support/firmware', None),
    ('GXW4232',   'https://www.grandstream.com/support/firmware', None),
    ('GXW4248',   'https://www.grandstream.com/support/firmware', None),
    ('GXW4248v2', 'https://www.grandstream.com/support/firmware', None),

    # ---------- Debian ----------
    ('debian',
     'https://www.debian.org/download',
     r'debian[_-](\d+\.\d+\.\d+)'),

    # ---------- PuTTY ----------
    ('putty',
     'https://www.chiark.greenend.org.uk/~sgtatham/putty/latest.html',
     r'(?:putty[-\s]|PuTTY\s+version\s+)(\d+\.\d+)'),

    # ---------- PHP ----------
    ('php',
     'https://www.php.net/downloads.php',
     r'(?:php[-\s]|PHP\s+)(\d+\.\d+\.\d+)'),

    # ---------- Python ----------
    ('python',
     'https://www.python.org/downloads/',
     r'(?:Python[-\s]|Python\s+)(\d+\.\d+\.\d+)'),

    # ---------- KeePass ----------
    ('keepass',
     'https://keepass.info/download.html',
     r'(?:KeePass[-\s]|KeePass\s+)(\d+\.\d+)'),

    # ---------- Zabbix ----------
    ('zabbix',
     'https://www.zabbix.com/release_notes',
     r'\b\d+\.\d+\.\d+\b'),

    # ---------- Proxmox ----------
    ('proxmox',
     'https://www.proxmox.com/en/downloads',
     r'(?:\s+)(\d+\.\d+(?:-\d+)?)'),

    # ---------- MikroTik RouterOS ----------
    ('mikrotik',
     'https://download.mikrotik.com/routeros/NEWESTa7.stable',
     None),

    # ---------- MikroTik SwitchOS ----------
    ('switchos',
     'https://mikrotik.com/download/switchos',
     None),

    # ---------- Winbox ----------
    ('winbox',
     'https://mikrotik.com/download/winbox',
     r'Winbox[^\d]*(\d+\.\d+)'),

    # ---------- VirtualBox ----------
    ('virtualbox',
     'https://www.virtualbox.org/wiki/Downloads',
     r'VirtualBox\s+(\d+\.\d+\.\d+)'),

    # ---------- Fedora ----------
    ('fedora',
     'https://endoflife.date/api/v1/products/fedora/',
     None),

    # ---------- Cisco Catalyst 1000 ----------
    ('catalyst1000',
     'https://www.cisco.com/c/en/us/support/docs/switches/catalyst-6500-series-switches/'
     '214946-recommended-releases-for-catalyst-2960-3.html',
     None),

    # ---------- Cisco SG250X-24P ----------
    ('SG250X-24P',
     'https://www.cisco.com/c/en/us/support/switches/250-series-smart-switches/products-release-notes-list.html',
     None),

    # ---------- Cisco CBS220-24P-4G ----------
    ('CBS220-24P-4G',
     'https://www.cisco.com/c/en/us/support/switches/business-220-series-smart-switches/series.html',
     None),
     
    # ---------- Cisco ISR 1100 (Cupertino)  ----------
    ('ISR1100-Cupertino',
     'https://www.cisco.com/c/en/us/td/docs/routers/access/1100/release/17-9/isr1k-rel-notes-xe-17-9-x.html',
     None),
]
