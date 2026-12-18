<div align="center">

<img src="docs/logo.png" width="112" alt="UpTrack">

# UpTrack

**Стежить за новими версіями прошивок і програм — прямо з телефона.**

Cisco · Grandstream · MikroTik · Debian · Fedora · PHP · Python · Zabbix · Proxmox · VirtualBox · PuTTY · KeePass

[![Збірка APK](https://github.com/winnerYuriy/UpTrack/actions/workflows/build-apk.yml/badge.svg)](https://github.com/winnerYuriy/UpTrack/actions/workflows/build-apk.yml)
[![Остання збірка](https://img.shields.io/github/v/release/winnerYuriy/UpTrack?include_prereleases&label=%D0%B7%D0%B1%D1%96%D1%80%D0%BA%D0%B0&color=2DD4BF)](https://github.com/winnerYuriy/UpTrack/releases)
![Android](https://img.shields.io/badge/Android-APK-3DDC84?logo=android&logoColor=white)
![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![Flet](https://img.shields.io/badge/Flet-1.1.4-0E1116)

[**⬇ Завантажити APK**](https://github.com/winnerYuriy/UpTrack/releases)

</div>

---

<table>
  <tr>
    <td align="center"><img src="docs/screenshots/versions.jpg" width="250"><br><sub><b>Версії</b> — що нового з минулої перевірки</sub></td>
    <td align="center"><img src="docs/screenshots/history.jpg" width="250"><br><sub><b>Зміни</b> — журнал усіх оновлень</sub></td>
    <td align="center"><img src="docs/screenshots/sources.jpg" width="250"><br><sub><b>Джерела</b> — що саме перевіряти</sub></td>
    <td align="center"><img src="docs/screenshots/settings.jpg" width="250"><br><sub><b>Налаштування</b> — розклад і сповіщення</sub></td>
  </tr>
</table>

## ✨ Можливості

| | |
|---|---|
| 🔍 **Одна кнопка — усі версії** | Обходить сайти виробників паралельно, з прогресом, і показує найновішу версію для кожного пристрою чи програми. |
| 🆕 **Видно, що змінилось** | Нові версії підсвічені позначкою «НОВА» і стрілкою «було → стало». Фільтри «Нові» і «Проблеми». |
| ⏰ **Автоперевірка** | Кожні 3, 6, 12 або 24 години у фоні, зі сповіщенням, коли виходить нова версія. |
| ✏️ **Свої джерела** | Додайте будь-яку сторінку з номером версії, з власним шаблоном або без нього. Кнопка «Перевірити зараз» одразу покаже результат. |
| 📜 **Історія** | Вкладка «Зміни» пам'ятає всі знайдені оновлення по днях. |
| 📤 **Звіт** | «Поділитися» надсилає звіт у форматі `versions.txt`. Старий `versions.txt` з ПК можна імпортувати. |
| 🔄 **Оновлює сам себе** | Помічає нову збірку UpTrack у Releases і пропонує завантажити APK під ваш телефон. |
| 🔒 **Усе локально** | Ні акаунтів, ні серверів: дані лежать лише в пам'яті телефона. |

## 📲 Встановлення

1. Відкрийте [Releases](https://github.com/winnerYuriy/UpTrack/releases) і завантажте найновіший APK:
   - `…-arm64-v8a.apk` — для більшості телефонів;
   - `…-armeabi-v7a.apk` — для старих 32-бітних.
2. Дозвольте встановлення з невідомих джерел, коли Android запитає.
3. Наступні версії встановлюються поверх, джерела й історія зберігаються.

> [!TIP]
> Щоб автоперевірка працювала надійно, вимкніть для UpTrack оптимізацію батареї:
> **Налаштування Android → Додатки → UpTrack → Батарея → Без обмежень**.

## 🌐 Що перевіряється з коробки

| Група | Джерела |
|---|---|
| **Cisco** | Catalyst 1000, SG250X-24P, CBS220-24P-4G, ISR 1100 (IOS XE Cupertino 17.9) |
| **Grandstream** | GXP16XX, GXP2140, GXW4216/v2, GXW4224/v2, GXW4232, GXW4248/v2 |
| **MikroTik** | RouterOS 7, SwitchOS, Winbox |
| **Програми** | Debian, Fedora, PHP, Python, PuTTY, KeePass, Zabbix, Proxmox VE, VirtualBox |

### Як додати своє джерело

На вкладці **«Джерела»** натисніть **+** і заповніть три поля:

| Поле | Приклад |
|---|---|
| Назва | `nginx` |
| Адреса сторінки | `https://nginx.org/en/download.html` |
| Шаблон версії *(необов'язково)* | `nginx-(\d+\.\d+\.\d+)` |

Без шаблону UpTrack шукає номер виду `1.2.3.4` або бере вбудований парсер
за назвою (`mikrotik`, `fedora`, `GXW…`, моделі Cisco). У шаблоні лише одна
група в дужках, і це сама версія.

## ⏰ Як працює автоперевірка

```mermaid
flowchart LR
    A[Автоперевірка увімкнена] --> B[Фонова служба Android<br/>тихе сповіщення в шторці]
    B --> C{Настав час?}
    C -- так --> D[Перевірка сайтів]
    D --> E{Є нові версії?}
    E -- так --> F[🔔 Сповіщення]
    D --> G[Нагадування переноситься<br/>на наступний раз]
    H[Android закрив додаток] --> I[🔔 «Час перевірити версії»]
    I -- торкання --> D
```

Python у Flet-додатку працює, поки живий процес, тож фонова служба не дає
Android його зупинити. Якщо система все ж закрила додаток (наприклад, його
змахнули зі списку недавніх), спрацює запасне нагадування через будильник
Android, і торкання запустить перевірку. При кожному запуску UpTrack
перевіряє сам, якщо час уже настав.

## 🛠 Розробка

Розробка на Fedora, Python 3.12+.

```bash
git clone https://github.com/winnerYuriy/UpTrack && cd UpTrack
python -m venv .venv && source .venv/bin/activate
pip install flet==1.1.4 flet-desktop==1.1.4 flet-notifications==1.1.4 requests packaging pytest

python -m pytest -q            # тести ядра
cd src && python main.py       # вікно додатка на ПК
cd src && python -m uptrack    # перевірка в консолі, звіт як versions.txt
```

<details>
<summary><b>Структура проєкту</b></summary>

```
src/
├── main.py                 інтерфейс (Flet): 4 вкладки, сповіщення, розклад
├── assets/icon.png         іконка додатка
├── android_res/            значок сповіщень (білий силует)
└── uptrack/
    ├── sources.py          стандартний список джерел і HTTP-налаштування
    ├── parsers.py          парсери версій (Cisco, Grandstream, MikroTik, Fedora…)
    ├── checker.py          паралельне завантаження і порівняння з минулою перевіркою
    ├── storage.py          uptrack.json: версії, історія, джерела, налаштування
    ├── schedule.py         розклад автоперевірки і тексти сповіщень
    ├── updater.py          перевірка нових збірок UpTrack у Releases
    └── __main__.py         консольний запуск
tests/                      pytest
scripts/                    веб-сервер і знімки екрана для CI
docs/                       логотип і знімки для README
```

</details>

### Збірка APK

Кожен push у `main` запускає [**Збірку APK**](.github/workflows/build-apk.yml):
тести → `flet build apk` (окремо arm64-v8a і armeabi-v7a) → підпис →
реліз `build-N` у Releases. Номер збірки потрапляє в додаток, і за ним
UpTrack знаходить свої оновлення.

Локально:

```bash
pip install flet-cli==1.1.4
flet build apk --yes          # Flet сам завантажить Flutter, JDK і Android SDK
```

<details>
<summary><b>Ключ підпису</b></summary>

Усі збірки підписуються одним ключем, тому нова версія стає поверх старої.
Ключ лежить у секретах репозиторію (**Settings → Secrets and variables → Actions**):

| Секрет | Що це |
|---|---|
| `ANDROID_KEYSTORE_B64` | `.jks`, закодований у base64 |
| `ANDROID_KEYSTORE_PASSWORD` | пароль сховища і ключа |
| `ANDROID_KEY_ALIAS` | псевдонім ключа |

Збережіть копію `.jks` і пароль у безпечному місці: без них оновити
встановлений додаток не вийде. Без секретів збірка підписується тимчасовим
ключем, і перед встановленням треба видалити попередню версію.

</details>

Workflow [**Перевірка джерел і знімок екрана**](.github/workflows/preview.yml)
проганяє справжню перевірку всіх сайтів з мережі GitHub і знімає екрани
веб-версії додатка.

## 💡 Походження

UpTrack виріс з консольного парсера версій **My_parser** (`app.py` + `settings.py`):
ядро і всі джерела перенесені майже без змін, а зверху з'явився мобільний
інтерфейс на [Flet](https://flet.dev).
