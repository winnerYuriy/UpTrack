# UpTrack

Android-додаток, який перевіряє найновіші версії прошивок і програм:
Cisco, Grandstream, MikroTik, а також Debian, Fedora, PHP, Python, PuTTY,
KeePass, Zabbix, Proxmox, VirtualBox. Ядро перевірки перенесене з
парсера `My_parser` (`app.py` + `settings.py`).

## Що вміє

- Кнопка **«Перевірити»** обходить усі сайти паралельно і показує прогрес.
- Нові версії підсвічуються з позначкою «НОВА» і стрілкою «було → стало».
- Фільтри «Усі / Нові / Проблеми», групи Cisco / Grandstream / MikroTik / Програми.
- Вкладка **«Зміни»** — журнал усіх знайдених оновлень.
- **Поділитися** звітом у форматі `versions.txt`, як у My_parser.
- **Імпорт versions.txt** з ПК, щоб перша перевірка на телефоні вже показала зміни.
- Дотик до рядка відкриває сайт виробника.
- Дані зберігаються лише на телефоні (`uptrack.json` у теці застосунку).

## Структура

```
src/
  main.py              екран (Flet)
  assets/icon.png      іконка
  uptrack/
    sources.py         список джерел і HTTP-налаштування (з settings.py)
    parsers.py         парсери версій (з app.py)
    checker.py         завантаження сторінок і порівняння з минулою перевіркою
    storage.py         збереження результатів і історії
    __main__.py        консольний запуск: python -m uptrack
tests/                 тести ядра (pytest)
```

Щоб додати джерело, допишіть рядок у `SOURCES` у `src/uptrack/sources.py`
(і, за потреби, парсер у `parsers.py`) — так само, як у `settings.py` My_parser.

## Запуск на ПК (Fedora)

```bash
python -m venv .venv && source .venv/bin/activate
pip install flet==1.1.4 flet-desktop==1.1.4 requests packaging pytest
python -m pytest -q          # тести ядра
cd src && python main.py     # вікно додатка
cd src && python -m uptrack  # перевірка в консолі, звіт як versions.txt
```

## Збірка APK

**GitHub Actions** (найпростіше): кожен push у `main` запускає
workflow «Збірка APK». Готовий файл — в артефакті `UpTrack-apk`
на сторінці запуску (Actions → потрібний запуск → Artifacts).

**Локально на Fedora:**

```bash
pip install flet-cli==1.1.4
flet build apk --yes
# результат: build/apk/*.apk
```

Flet сам завантажить Flutter SDK, JDK і Android SDK при першій збірці
(кілька гігабайт).

APK підписаний налагоджувальним ключем — його можна ставити на телефон
напряму («Дозволити встановлення з невідомих джерел»). Для Google Play
знадобиться власний ключ підпису.

## Workflow «Перевірка джерел і знімок екрана»

Запускає справжню перевірку всіх сайтів з мережі GitHub (файл `versions.txt`)
і робить знімки екрана веб-версії додатка. Результат — в артефакті `preview`.

## Що буде далі

- Редагування списку джерел у самому додатку.
- Фонові перевірки за розкладом зі сповіщеннями.
