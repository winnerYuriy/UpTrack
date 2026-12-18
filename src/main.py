"""UpTrack — екран додатка (Flet).

Ядро перевірки лежить у пакеті uptrack; тут лише інтерфейс,
редагування джерел і автоперевірка зі сповіщеннями.
"""

from __future__ import annotations

import asyncio
import logging
import os
from datetime import datetime, timedelta
from urllib.parse import urlparse

import flet as ft

from uptrack import __version__
from uptrack.checker import (
    GROUP_ORDER,
    STATUS_ERROR,
    STATUS_FIRST,
    STATUS_MISSING,
    STATUS_NEW,
    CheckReport,
    check_all,
    format_report,
    group_of,
)
from uptrack.schedule import (
    INTERVALS_HOURS,
    is_due,
    new_versions_message,
    next_due,
    problems_message,
)
from uptrack.sources import SOURCES
from uptrack.storage import Store, validate_source
from uptrack.updater import BUILD, VERSION, UpdateError, check_for_update

try:  # сповіщення є в APK; без пакета додаток працює, лише без сповіщень
    import flet_notifications as ftn
except ImportError:  # pragma: no cover
    ftn = None

# ====================== ПАЛІТРА ======================
BG = "#0E1116"
SURFACE = "#161B22"
SURFACE_HI = "#1F2630"
BORDER = "#262E3A"
TEXT = "#E6EAF0"
MUTED = "#8B95A5"
ACCENT = "#2DD4BF"        # нова версія
ACCENT_SOFT = "#123C38"
WARN = "#F5A524"          # проблема
DANGER = "#F87171"
MONO = "monospace"

GROUP_ICONS = {
    "Cisco": ft.Icons.DNS_ROUNDED,
    "Grandstream": ft.Icons.PHONE_IN_TALK_ROUNDED,
    "MikroTik": ft.Icons.ROUTER_ROUNDED,
    "Програми": ft.Icons.APPS_ROUNDED,
}

MONTHS = [
    "січня", "лютого", "березня", "квітня", "травня", "червня",
    "липня", "серпня", "вересня", "жовтня", "листопада", "грудня",
]

# Ідентифікатори сповіщень
NOTIF_SERVICE = 1001     # постійне сповіщення фонової служби
NOTIF_REMINDER = 1002    # запасне нагадування, якщо Android закрив додаток
NOTIF_NEW = 1003         # знайдено нові версії
NOTIF_PROBLEMS = 1004    # не вдалося перевірити
NOTIF_TEST = 1005
NOTIF_APP_UPDATE = 1006

CH_UPDATES = "updates"
CH_SERVICE = "service"

SCHEDULER_TICK = 60      # секунд між переглядами розкладу

logger = logging.getLogger("uptrack")


def human_time(iso_or_dt) -> str:
    if isinstance(iso_or_dt, datetime):
        dt = iso_or_dt
    else:
        try:
            dt = datetime.fromisoformat(iso_or_dt)
        except (TypeError, ValueError):
            return iso_or_dt or ""
    now = datetime.now()
    hm = dt.strftime("%H:%M")
    if dt.date() == now.date():
        return f"сьогодні о {hm}"
    if (dt.date() - now.date()).days == 1:
        return f"завтра о {hm}"
    if (now.date() - dt.date()).days == 1:
        return f"учора о {hm}"
    return f"{dt.day} {MONTHS[dt.month - 1]} о {hm}"


def setup_logging(store: Store) -> None:
    logger.setLevel(logging.INFO)
    if logger.handlers:
        return
    try:
        store.dir.mkdir(parents=True, exist_ok=True)
        fh = logging.FileHandler(store.dir / "uptrack.log", mode="w", encoding="utf-8")
        fh.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
        logger.addHandler(fh)
    except OSError:
        pass
    logger.addHandler(logging.StreamHandler())


def demo_report() -> CheckReport:
    """Приклад даних для знімків екрана (UPTRACK_DEMO=1)."""
    from uptrack.checker import CheckResult, display_name_of

    sample = {
        "catalyst1000": ("15.2(7)E13", "15.2(7)E12"), "SG250X-24P": ("2.5.9.55", None),
        "CBS220-24P-4G": ("2.0.2.17", None), "ISR1100-Cupertino": ("17.9.9", None),
        "GXP16XX": ("1.0.7.81", None), "GXP2140": ("1.0.11.106", None),
        "mikrotik": ("7.22.3", "7.22.2"), "switchos": ("2.18", None), "winbox": ("4.1", None),
        "php": ("8.5.6", None), "python": ("3.14.5", None), "zabbix": ("7.4.10", None),
        "proxmox": (None, None), "putty": ("0.83", None),
    }
    results = []
    for name, url, _ in SOURCES:
        if name not in sample:
            continue
        ver, prev = sample[name]
        status = STATUS_NEW if prev else ("same" if ver else STATUS_ERROR)
        results.append(CheckResult(
            name, display_name_of(name), group_of(name), url, ver, prev or ver, status,
            None if ver else "Немає з'єднання",
        ))
    results.sort(key=lambda r: (GROUP_ORDER.index(r.group), r.display_name.lower()))
    return CheckReport(datetime.now().isoformat(timespec="seconds"), results)


# ====================== ЕЛЕМЕНТИ ======================

def stat_pill(label: str, value: str, color: str) -> ft.Control:
    return ft.Container(
        expand=True,
        padding=ft.Padding.symmetric(horizontal=14, vertical=12),
        border_radius=14,
        bgcolor=SURFACE_HI,
        content=ft.Column(
            spacing=2,
            controls=[
                ft.Text(value, size=22, weight=ft.FontWeight.W_700, color=color),
                ft.Text(label, size=12, color=MUTED),
            ],
        ),
    )


def badge(text: str, fg: str, bg: str) -> ft.Control:
    return ft.Container(
        padding=ft.Padding.symmetric(horizontal=8, vertical=2),
        border_radius=20,
        bgcolor=bg,
        content=ft.Text(text, size=11, weight=ft.FontWeight.W_700, color=fg),
    )


def section_title(text: str) -> ft.Control:
    return ft.Container(
        padding=ft.Padding.only(left=4, right=4, top=14, bottom=6),
        content=ft.Text(text.upper(), size=12, weight=ft.FontWeight.W_700, color=MUTED),
    )


def card(*controls: ft.Control, padding=16) -> ft.Control:
    return ft.Container(
        padding=padding,
        border_radius=16,
        bgcolor=SURFACE,
        border=ft.Border.all(1, BORDER),
        content=ft.Column(spacing=12, controls=list(controls)),
    )


def text_field(label: str, value: str = "", hint: str | None = None, **kw) -> ft.TextField:
    return ft.TextField(
        label=label,
        value=value,
        hint_text=hint,
        filled=True,
        bgcolor=SURFACE_HI,
        border_radius=12,
        border_color=BORDER,
        focused_border_color=ACCENT,
        text_size=15,
        **kw,
    )


def host_of(url: str) -> str:
    try:
        return urlparse(url).netloc or url
    except ValueError:
        return url


async def main(page: ft.Page) -> None:
    store = Store()
    setup_logging(store)

    page.title = "UpTrack"
    page.bgcolor = BG
    page.padding = 0
    page.theme_mode = ft.ThemeMode.DARK
    page.dark_theme = ft.Theme(color_scheme_seed=ACCENT, use_material3=True)
    page.theme = page.dark_theme

    is_android = page.platform in (ft.PagePlatform.ANDROID, ft.PagePlatform.ANDROID_TV)

    if os.environ.get("UPTRACK_DEMO") == "1":
        store.last_report = demo_report()
        store.history = [
            {"date": "2026-12-12T09:15:00", "name": "php", "old": "8.5.5", "new": "8.5.6"},
            {"date": "2026-12-16T21:40:00", "name": "zabbix", "old": "7.4.9", "new": "7.4.10"},
            {"date": store.last_report.checked_at, "name": "Cisco catalyst1000",
             "old": "15.2(7)E12", "new": "15.2(7)E13"},
            {"date": store.last_report.checked_at, "name": "mikrotik",
             "old": "7.22.2", "new": "7.22.3"},
        ]

    state = {"checking": False, "filter": "all", "tab": 0, "update": None,
             "update_msg": ""}

    # ====================== СПОВІЩЕННЯ ======================
    notif = None

    async def on_notif_tap(e):
        payload = getattr(e, "payload", None) or ""
        if payload == "check":
            await run_check()
        elif payload == "update":
            state["tab"] = 0
            page.navigation_bar.selected_index = 0
            render()
        elif payload == "new":
            state["tab"] = 0
            state["filter"] = "new"
            filter_btn.selected = ["new"]
            page.navigation_bar.selected_index = 0
            render()

    if ftn is not None:
        try:
            notif = ftn.Notifications(
                on_tap=on_notif_tap,
                **({"android_default_icon": "ic_stat_uptrack"} if is_android else {}),
            )
        except Exception:  # noqa: BLE001
            logger.exception("Сповіщення недоступні")
            notif = None

    def android_opts(channel: str, **kw):
        if ftn is None or not is_android:
            return None
        return ftn.NotificationOptions(
            android=ftn.AndroidOptions(channel=channel, color=ACCENT, **kw)
        )

    async def ensure_channels():
        if not (notif and is_android):
            return
        try:
            await notif.create_channel(ftn.NotificationChannel(
                id=CH_UPDATES, name="Нові версії",
                description="Знайдено оновлення прошивок і програм",
                importance=ftn.AndroidImportance.HIGH,
            ))
            await notif.create_channel(ftn.NotificationChannel(
                id=CH_SERVICE, name="Фонова автоперевірка",
                description="Постійне сповіщення, поки увімкнено автоперевірку",
                importance=ftn.AndroidImportance.LOW,
                play_sound=False, enable_vibration=False, show_badge=False,
            ))
        except Exception:  # noqa: BLE001
            logger.exception("Не вдалося створити канали сповіщень")

    async def notify_system(nid: int, title: str, body: str, payload: str):
        if not notif:
            return
        try:
            await notif.show(nid, title=title, body=body, payload=payload,
                             options=android_opts(CH_UPDATES))
        except Exception:  # noqa: BLE001
            logger.exception("Не вдалося показати сповіщення")

    async def schedule_reminder():
        """Нагадування через інтервал + 30 хв. Спрацює, лише якщо Android закрив
        додаток і автоперевірка не відбулася: кожна перевірка його переносить."""
        if not notif or not store.settings["auto_check"]:
            return
        last = store.last_report.checked_at if store.last_report else None
        when = max(next_due(last, store.settings["interval_hours"]), datetime.now())
        when += timedelta(minutes=30)
        try:
            await notif.cancel(NOTIF_REMINDER)
            await notif.schedule(
                NOTIF_REMINDER,
                when=when,
                title="Час перевірити версії",
                body="Android зупинив UpTrack у фоні. Торкніться, щоб перевірити зараз.",
                payload="check",
                options=android_opts(CH_UPDATES),
            )
        except Exception:  # noqa: BLE001 — на ПК і в браузері розкладу немає
            logger.info("Нагадування за розкладом недоступне на цій платформі")

    async def start_background():
        """Фонова служба тримає процес живим, а нагадування — запасний варіант."""
        if not notif:
            return
        hours = store.settings["interval_hours"]
        if is_android:
            try:
                await notif.start_foreground_service(
                    NOTIF_SERVICE,
                    title="UpTrack стежить за версіями",
                    body=f"Автоперевірка кожні {hours} год",
                    payload="open",
                    options=android_opts(CH_SERVICE, ongoing=True, silent=True,
                                         show_timestamp=False),
                    start_type=ftn.AndroidServiceStartType.STICKY,
                    service_types=[ftn.AndroidForegroundServiceType.SPECIAL_USE],
                )
            except Exception:  # noqa: BLE001
                logger.exception("Не вдалося запустити фонову службу")
        await schedule_reminder()

    async def stop_background():
        if not notif:
            return
        try:
            if is_android:
                await notif.stop_foreground_service()
            await notif.cancel(NOTIF_REMINDER)
        except Exception:  # noqa: BLE001
            logger.exception("Не вдалося зупинити фонову службу")

    # ====================== ШАПКА ======================
    subtitle = ft.Text("", size=13, color=MUTED)
    progress_bar = ft.ProgressBar(value=0, color=ACCENT, bgcolor=SURFACE_HI, bar_height=4,
                                  border_radius=4, visible=False)
    progress_text = ft.Text("", size=12, color=MUTED, visible=False)
    title_text = ft.Text("UpTrack", size=26, weight=ft.FontWeight.W_800, color=TEXT)
    header_actions = ft.Row(spacing=0)

    header = ft.Container(
        padding=ft.Padding.only(left=20, right=12, top=12, bottom=8),
        content=ft.Column(
            spacing=10,
            controls=[
                ft.Row(
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    controls=[ft.Column(spacing=0, controls=[title_text, subtitle]),
                              header_actions],
                ),
                progress_bar,
                progress_text,
            ],
        ),
    )

    def notify(msg: str, action: str | None = None, on_action=None):
        page.show_dialog(ft.SnackBar(ft.Text(msg), bgcolor=SURFACE_HI, action=action,
                                     on_action=on_action))

    # ====================== ДІЇ ЗІ ЗВІТОМ ======================
    async def share_report(e=None):
        if not store.last_report:
            notify("Ще немає результатів, щоб поділитися")
            return
        text = format_report(store.last_report)
        try:
            await ft.Share().share_text(text, subject="UpTrack: версії")
        except Exception:  # noqa: BLE001 — на ПК поділитися може бути недоступно
            await ft.Clipboard().set(text)
            notify("Звіт скопійовано")

    async def copy_report(e=None):
        if not store.last_report:
            notify("Ще немає результатів")
            return
        await ft.Clipboard().set(format_report(store.last_report))
        notify("Звіт скопійовано у буфер")

    async def import_versions(e=None):
        files = await ft.FilePicker().pick_files(
            dialog_title="Оберіть versions.txt",
            allowed_extensions=["txt"],
            file_type=ft.FilePickerFileType.CUSTOM,
            with_data=True,
        )
        if not files:
            return
        f = files[0]
        try:
            raw = f.bytes if f.bytes is not None else open(f.path, "rb").read()
            n = store.import_versions_txt(raw.decode("utf-8", errors="replace"))
        except Exception as ex:  # noqa: BLE001
            notify(f"Не вдалося прочитати файл: {ex}")
            return
        notify(f"Імпортовано версій: {n}. Наступна перевірка покаже зміни відносно них.")

    async def open_url(url: str):
        try:
            await ft.UrlLauncher().launch_url(url)
        except Exception:  # noqa: BLE001
            notify("Не вдалося відкрити сайт")

    report_menu = ft.PopupMenuButton(
        icon=ft.Icons.MORE_VERT_ROUNDED,
        icon_color=MUTED,
        items=[
            ft.PopupMenuItem(content="Копіювати звіт", icon=ft.Icons.CONTENT_COPY_ROUNDED,
                             on_click=copy_report),
            ft.PopupMenuItem(content="Імпорт versions.txt", icon=ft.Icons.UPLOAD_FILE_ROUNDED,
                             on_click=import_versions),
        ],
    )
    share_btn = ft.IconButton(ft.Icons.SHARE_ROUNDED, icon_color=MUTED, tooltip="Поділитися",
                              on_click=share_report)

    # ====================== ВКЛАДКА «ВЕРСІЇ» ======================
    stats_row = ft.Row(spacing=10)
    filter_btn = ft.SegmentedButton(
        selected=["all"],
        show_selected_icon=False,
        segments=[
            ft.Segment(value="all", label=ft.Text("Усі")),
            ft.Segment(value="new", label=ft.Text("Нові")),
            ft.Segment(value="problems", label=ft.Text("Проблеми")),
        ],
    )
    versions_list = ft.ListView(expand=True, spacing=6,
                                padding=ft.Padding.only(left=16, right=16, bottom=96))
    update_banner = ft.Container(visible=False)

    async def download_update(e=None):
        info = state["update"]
        if info:
            await open_url(info.apk_url or info.page_url)

    def render_banner():
        info = state["update"]
        update_banner.visible = info is not None
        if not info:
            return
        update_banner.padding = ft.Padding.only(left=16, right=16, top=6, bottom=2)
        update_banner.content = ft.Container(
            padding=ft.Padding.only(left=14, right=8, top=10, bottom=10),
            border_radius=14,
            bgcolor=ACCENT_SOFT,
            border=ft.Border.all(1, ACCENT),
            content=ft.Row(
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    ft.Icon(ft.Icons.SYSTEM_UPDATE_ROUNDED, color=ACCENT, size=22),
                    ft.Column(spacing=0, expand=True, controls=[
                        ft.Text(f"Доступна версія {info.version}", size=14,
                                weight=ft.FontWeight.W_700, color=TEXT),
                        ft.Text(f"У вас {VERSION}", size=12, color=MUTED),
                    ]),
                    ft.FilledButton("Завантажити", on_click=download_update,
                                    style=ft.ButtonStyle(bgcolor=ACCENT, color=BG)),
                ],
            ),
        )

    async def run_update_check(e=None, silent: bool = False):
        if not silent:
            state["update_msg"] = "Перевіряю…"
            render()
        try:
            info = await asyncio.to_thread(check_for_update, BUILD)
        except UpdateError as ex:
            state["update_msg"] = str(ex)
            if not silent:
                render()
            return
        except Exception as ex:  # noqa: BLE001
            logger.exception("Перевірка оновлень")
            state["update_msg"] = f"Помилка: {ex}"
            if not silent:
                render()
            return
        state["update"] = info
        state["update_msg"] = (f"Доступна версія {info.version}" if info
                               else "У вас найновіша версія")
        render()
        if info and silent and notif:
            await notify_system(NOTIF_APP_UPDATE, "Оновлення UpTrack",
                                f"Доступна версія {info.version}", "update")

    def result_row(r) -> ft.Control:
        is_new = r.status == STATUS_NEW
        problem = r.status in (STATUS_MISSING, STATUS_ERROR)

        if is_new:
            sub = ft.Row(spacing=6, controls=[
                ft.Text(r.previous or "", size=12, color=MUTED, font_family=MONO),
                ft.Icon(ft.Icons.ARROW_FORWARD_ROUNDED, size=12, color=ACCENT),
                ft.Text(r.version or "", size=12, color=ACCENT, font_family=MONO),
            ])
        elif problem:
            reason = r.error or "Версію на сторінці не знайдено"
            known = f" · відома {r.previous}" if r.previous else ""
            sub = ft.Text(reason + known, size=12, color=WARN)
        elif r.status == STATUS_FIRST:
            sub = ft.Text("Перша перевірка", size=12, color=MUTED)
        else:
            sub = ft.Text("Без змін", size=12, color=MUTED)

        if problem:
            trailing = ft.Icon(ft.Icons.ERROR_OUTLINE_ROUNDED, color=WARN, size=20)
        else:
            trailing = ft.Text(r.version, size=15, weight=ft.FontWeight.W_600,
                               color=ACCENT if is_new else TEXT, font_family=MONO)

        title_row = ft.Row(spacing=8, controls=[
            ft.Text(r.display_name, size=15, weight=ft.FontWeight.W_600, color=TEXT,
                    max_lines=1, overflow=ft.TextOverflow.ELLIPSIS, expand=True),
        ])
        if is_new:
            title_row.controls.append(badge("НОВА", BG, ACCENT))

        async def on_tap(e, url=r.url):
            await open_url(url)

        return ft.Container(
            padding=ft.Padding.symmetric(horizontal=14, vertical=12),
            border_radius=14,
            bgcolor=ACCENT_SOFT if is_new else SURFACE,
            border=ft.Border.all(1, ACCENT if is_new else BORDER),
            ink=True,
            on_click=on_tap,
            content=ft.Row(
                spacing=12,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[ft.Column(spacing=3, expand=True, controls=[title_row, sub]), trailing],
            ),
        )

    def group_header(group: str, items: list) -> ft.Control:
        new_n = sum(1 for r in items if r.status == STATUS_NEW)
        right = f"{len(items)}" + (f" · нових {new_n}" if new_n else "")
        return ft.Container(
            padding=ft.Padding.only(left=4, right=4, top=14, bottom=4),
            content=ft.Row(
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                controls=[
                    ft.Row(spacing=8, controls=[
                        ft.Icon(GROUP_ICONS.get(group, ft.Icons.APPS_ROUNDED), size=16, color=MUTED),
                        ft.Text(group.upper(), size=12, weight=ft.FontWeight.W_700, color=MUTED),
                    ]),
                    ft.Text(right, size=12, color=MUTED),
                ],
            ),
        )

    def empty_state() -> ft.Control:
        n = len(store.enabled_sources())
        return ft.Container(
            padding=ft.Padding.only(top=60, left=24, right=24),
            content=ft.Column(
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                spacing=12,
                controls=[
                    ft.Container(
                        width=88, height=88, border_radius=44, bgcolor=ACCENT_SOFT,
                        alignment=ft.Alignment.CENTER,
                        content=ft.Icon(ft.Icons.RADAR_ROUNDED, size=44, color=ACCENT),
                    ),
                    ft.Text("Ще не перевіряли", size=20, weight=ft.FontWeight.W_700, color=TEXT),
                    ft.Text(
                        f"Натисніть «Перевірити», і UpTrack обійде {n} джерел: "
                        "прошивки Cisco, Grandstream, MikroTik і програми.",
                        size=14, color=MUTED, text_align=ft.TextAlign.CENTER,
                    ),
                ],
            ),
        )

    def render_versions():
        rep = store.last_report
        if rep is None:
            stats_row.controls = []
            filter_btn.visible = False
            versions_list.controls = [empty_state()]
            return

        found = sum(1 for r in rep.results if r.version)
        stats_row.controls = [
            stat_pill("знайдено", f"{found}/{len(rep.results)}", TEXT),
            stat_pill("нових", str(rep.new_count), ACCENT if rep.new_count else TEXT),
            stat_pill("проблем", str(rep.problem_count), WARN if rep.problem_count else TEXT),
        ]
        filter_btn.visible = True

        flt = state["filter"]
        items = rep.results
        if flt == "new":
            items = [r for r in items if r.status == STATUS_NEW]
        elif flt == "problems":
            items = [r for r in items if r.status in (STATUS_MISSING, STATUS_ERROR)]

        controls: list[ft.Control] = []
        for group in GROUP_ORDER:
            g_items = [r for r in items if r.group == group]
            if not g_items:
                continue
            controls.append(group_header(group, g_items))
            controls.extend(result_row(r) for r in g_items)
        if not controls:
            msg = "Нових версій немає" if flt == "new" else "Проблем немає"
            controls = [ft.Container(
                padding=ft.Padding.only(top=40),
                alignment=ft.Alignment.CENTER,
                content=ft.Text(msg, color=MUTED, size=15),
            )]
        versions_list.controls = controls

    # ====================== ВКЛАДКА «ЗМІНИ» ======================
    history_list = ft.ListView(expand=True, spacing=6,
                               padding=ft.Padding.only(left=16, right=16, top=8, bottom=96))

    def render_history():
        if not store.history:
            history_list.controls = [ft.Container(
                padding=ft.Padding.only(top=60),
                alignment=ft.Alignment.CENTER,
                content=ft.Column(
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                    controls=[
                        ft.Icon(ft.Icons.HISTORY_ROUNDED, size=40, color=MUTED),
                        ft.Text("Змін ще не було", size=16, color=TEXT),
                        ft.Text("Тут з'являтимуться нові версії, знайдені перевірками.",
                                size=13, color=MUTED, text_align=ft.TextAlign.CENTER),
                    ],
                ),
            )]
            return
        rows: list[ft.Control] = []
        last_day = None
        for h in reversed(store.history):
            day = (h.get("date") or "")[:10]
            if day != last_day:
                last_day = day
                rows.append(ft.Container(
                    padding=ft.Padding.only(left=4, top=12, bottom=2),
                    content=ft.Text(human_time(h.get("date", "")).split(" о ")[0].capitalize(),
                                    size=12, weight=ft.FontWeight.W_700, color=MUTED),
                ))
            rows.append(ft.Container(
                padding=ft.Padding.symmetric(horizontal=14, vertical=12),
                border_radius=14, bgcolor=SURFACE, border=ft.Border.all(1, BORDER),
                content=ft.Row(controls=[
                    ft.Text(h.get("name", ""), size=15, weight=ft.FontWeight.W_600, color=TEXT,
                            expand=True),
                    ft.Text(h.get("old") or "—", size=13, color=MUTED, font_family=MONO),
                    ft.Icon(ft.Icons.ARROW_FORWARD_ROUNDED, size=14, color=ACCENT),
                    ft.Text(h.get("new") or "", size=13, color=ACCENT, font_family=MONO,
                            weight=ft.FontWeight.W_600),
                ]),
            ))
        history_list.controls = rows

    # ====================== ВКЛАДКА «ДЖЕРЕЛА» ======================
    sources_list = ft.ListView(expand=True, spacing=6,
                               padding=ft.Padding.only(left=16, right=16, top=4, bottom=40))

    def save_sources(sources: list[dict], msg: str | None = None,
                     undo: list[dict] | None = None):
        store.set_sources(sources)
        render()
        if msg:
            if undo is not None:
                def do_undo(e):
                    store.set_sources(undo)
                    render()
                notify(msg, action="Повернути", on_action=do_undo)
            else:
                notify(msg)

    def toggle_source(index: int, value: bool):
        sources = store.sources
        sources[index]["enabled"] = value
        save_sources(sources)

    def edit_source(index: int | None):
        """Діалог додавання (index=None) або редагування джерела."""
        sources = store.sources
        src = sources[index] if index is not None else {
            "name": "", "url": "", "pattern": None, "enabled": True}
        others = [s["name"] for i, s in enumerate(sources) if i != index]

        f_name = text_field("Назва", src["name"], "Наприклад, nginx")
        f_url = text_field("Адреса сторінки", src["url"], "https://…",
                           keyboard_type=ft.KeyboardType.URL)
        f_pattern = text_field("Шаблон версії (необов'язково)", src["pattern"] or "",
                               r"Наприклад, nginx-(\d+\.\d+\.\d+)")
        error_text = ft.Text("", color=DANGER, size=13, visible=False)
        test_text = ft.Text("", size=13, color=MUTED, visible=False)
        test_btn = ft.TextButton("Перевірити зараз", icon=ft.Icons.PLAY_ARROW_ROUNDED)

        def show_error(msg: str | None):
            error_text.value = msg or ""
            error_text.visible = bool(msg)

        def read_fields() -> tuple[str, str, str | None]:
            return (f_name.value.strip(), f_url.value.strip(), f_pattern.value.strip() or None)

        async def run_test(e):
            name, url, pattern = read_fields()
            err = validate_source(name, url, pattern, others)
            show_error(err)
            if err:
                page.update()
                return
            test_btn.disabled = True
            test_text.visible = True
            test_text.color = MUTED
            test_text.value = "Завантажую сторінку…"
            page.update()
            try:
                rep = await asyncio.to_thread(check_all, {}, [(name, url, pattern)])
                r = rep.results[0]
                if r.version:
                    test_text.value = f"Знайдено версію {r.version}"
                    test_text.color = ACCENT
                else:
                    test_text.value = r.error or "Сторінка завантажилась, але версію не знайдено"
                    test_text.color = WARN
            except Exception as ex:  # noqa: BLE001
                test_text.value = f"Помилка: {ex}"
                test_text.color = WARN
            test_btn.disabled = False
            page.update()

        test_btn.on_click = run_test

        def save(e):
            name, url, pattern = read_fields()
            err = validate_source(name, url, pattern, others)
            show_error(err)
            if err:
                page.update()
                return
            current = store.sources
            item = {"name": name, "url": url, "pattern": pattern,
                    "enabled": src.get("enabled", True)}
            if index is None:
                current.append(item)
                msg = f"Додано джерело {name}"
            else:
                current[index] = item
                msg = "Зміни збережено"
            page.pop_dialog()
            save_sources(current, msg)

        def delete(e):
            before = store.sources
            current = [dict(s) for s in before]
            removed = current.pop(index)
            page.pop_dialog()
            save_sources(current, f"Видалено {removed['name']}", undo=before)

        actions: list[ft.Control] = []
        if index is not None:
            actions.append(ft.TextButton("Видалити", on_click=delete,
                                         style=ft.ButtonStyle(color=DANGER)))
        actions += [
            ft.TextButton("Скасувати", on_click=lambda e: page.pop_dialog()),
            ft.FilledButton("Зберегти", on_click=save,
                            style=ft.ButtonStyle(bgcolor=ACCENT, color=BG)),
        ]

        page.show_dialog(ft.AlertDialog(
            title=ft.Text("Нове джерело" if index is None else "Джерело"),
            bgcolor=SURFACE,
            scrollable=True,
            content=ft.Column(
                tight=True,
                spacing=12,
                width=420,
                controls=[
                    f_name,
                    f_url,
                    f_pattern,
                    ft.Text(
                        "Без шаблону UpTrack шукає версію виду 1.2.3.4 або бере вбудований "
                        "парсер за назвою (mikrotik, fedora, GXW…, Cisco). У шаблоні — "
                        "одна група в дужках: сама версія.",
                        size=12, color=MUTED,
                    ),
                    error_text,
                    ft.Row([test_btn]),
                    test_text,
                ],
            ),
            actions=actions,
        ))

    def confirm_reset(e=None):
        def do_reset(ev):
            before = store.sources
            page.pop_dialog()
            store.reset_sources()
            render()

            def undo(_):
                store.set_sources(before)
                render()

            notify("Повернуто стандартний список", action="Повернути", on_action=undo)

        page.show_dialog(ft.AlertDialog(
            title=ft.Text("Повернути стандартний список?"),
            bgcolor=SURFACE,
            content=ft.Text(f"Буде {len(SOURCES)} джерел з початкової версії UpTrack. "
                            "Додані вами джерела зникнуть.", color=MUTED),
            actions=[
                ft.TextButton("Скасувати", on_click=lambda ev: page.pop_dialog()),
                ft.FilledButton("Повернути", on_click=do_reset,
                                style=ft.ButtonStyle(bgcolor=ACCENT, color=BG)),
            ],
        ))

    sources_menu = ft.PopupMenuButton(
        icon=ft.Icons.MORE_VERT_ROUNDED,
        icon_color=MUTED,
        items=[
            ft.PopupMenuItem(content="Повернути стандартний список",
                             icon=ft.Icons.RESTORE_ROUNDED, on_click=confirm_reset),
        ],
    )
    add_btn = ft.IconButton(ft.Icons.ADD_ROUNDED, icon_color=ACCENT, tooltip="Додати джерело",
                            on_click=lambda e: edit_source(None))

    def source_row(i: int, s: dict) -> ft.Control:
        group = group_of(s["name"])
        sub = host_of(s["url"]) + (" · свій шаблон" if s.get("pattern") else "")
        enabled = s.get("enabled", True)
        return ft.Container(
            padding=ft.Padding.only(left=14, right=6, top=8, bottom=8),
            border_radius=14,
            bgcolor=SURFACE,
            border=ft.Border.all(1, BORDER),
            ink=True,
            on_click=lambda e, i=i: edit_source(i),
            opacity=1.0 if enabled else 0.55,
            content=ft.Row(
                spacing=12,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    ft.Icon(GROUP_ICONS.get(group, ft.Icons.APPS_ROUNDED), size=20, color=MUTED),
                    ft.Column(spacing=2, expand=True, controls=[
                        ft.Text(s["name"], size=15, weight=ft.FontWeight.W_600, color=TEXT,
                                max_lines=1, overflow=ft.TextOverflow.ELLIPSIS),
                        ft.Text(sub, size=12, color=MUTED, max_lines=1,
                                overflow=ft.TextOverflow.ELLIPSIS),
                    ]),
                    ft.Switch(value=enabled, active_color=ACCENT,
                              on_change=lambda e, i=i: toggle_source(i, e.control.value)),
                ],
            ),
        )

    def render_sources():
        sources = store.sources
        on = sum(1 for s in sources if s.get("enabled", True))
        rows: list[ft.Control] = [ft.Container(
            padding=ft.Padding.only(left=4, top=6, bottom=4),
            content=ft.Text(f"Увімкнено {on} з {len(sources)}. "
                            "Торкніться джерела, щоб змінити його.", size=13, color=MUTED),
        )]
        rows += [source_row(i, s) for i, s in enumerate(sources)]
        sources_list.controls = rows

    # ====================== ВКЛАДКА «НАЛАШТУВАННЯ» ======================
    auto_switch = ft.Switch(active_color=ACCENT)
    interval_btn = ft.SegmentedButton(
        show_selected_icon=False,
        selected=[str(store.settings["interval_hours"])],
        segments=[ft.Segment(value=str(h), label=ft.Text(f"{h} год")) for h in INTERVALS_HOURS],
    )
    problems_switch = ft.Switch(active_color=ACCENT)
    updates_switch = ft.Switch(active_color=ACCENT)
    next_text = ft.Text("", size=13, color=MUTED)
    settings_list = ft.ListView(expand=True, spacing=0,
                                padding=ft.Padding.only(left=16, right=16, top=4, bottom=40))

    async def on_auto_change(e):
        enabled = bool(auto_switch.value)
        if enabled and notif:
            try:
                granted = await notif.request_permissions()
            except Exception:  # noqa: BLE001
                granted = True
            if granted is False:
                auto_switch.value = False
                notify("Без дозволу на сповіщення автоперевірка не зможе повідомити "
                       "про оновлення. Дозвольте сповіщення в налаштуваннях Android.")
                page.update()
                return
        store.update_settings(auto_check=enabled)
        if enabled:
            await ensure_channels()
            await start_background()
            notify(f"Автоперевірка увімкнена: кожні {store.settings['interval_hours']} год")
        else:
            await stop_background()
            notify("Автоперевірку вимкнено")
        render()

    async def on_interval_change(e):
        hours = int((interval_btn.selected or [str(store.settings["interval_hours"])])[0])
        store.update_settings(interval_hours=hours)
        if store.settings["auto_check"]:
            await start_background()   # оновлює текст служби і переносить нагадування
        render()

    def on_problems_change(e):
        store.update_settings(notify_problems=bool(problems_switch.value))

    def on_updates_change(e):
        store.update_settings(check_updates=bool(updates_switch.value))

    async def send_test(e):
        if not notif:
            notify("Сповіщення на цьому пристрої недоступні")
            return
        try:
            await notif.request_permissions()
        except Exception:  # noqa: BLE001
            pass
        await ensure_channels()
        await notify_system(NOTIF_TEST, "UpTrack",
                            "Так виглядатиме сповіщення про нову версію", "new")

    auto_switch.on_change = on_auto_change
    interval_btn.on_change = on_interval_change
    problems_switch.on_change = on_problems_change
    updates_switch.on_change = on_updates_change

    def setting_row(title: str, sub: str, control: ft.Control) -> ft.Control:
        return ft.Row(
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                ft.Column(spacing=2, expand=True, controls=[
                    ft.Text(title, size=15, weight=ft.FontWeight.W_600, color=TEXT),
                    ft.Text(sub, size=12, color=MUTED),
                ]),
                control,
            ],
        )

    def render_settings():
        st = store.settings
        auto_switch.value = st["auto_check"]
        problems_switch.value = st["notify_problems"]
        updates_switch.value = st["check_updates"]
        interval_btn.selected = [str(st["interval_hours"])]
        interval_btn.disabled = not st["auto_check"]
        last = store.last_report.checked_at if store.last_report else None
        if st["auto_check"]:
            due = next_due(last, st["interval_hours"])
            next_text.value = "Наступна перевірка: " + (
                "зараз" if due <= datetime.now() else human_time(due))
        else:
            next_text.value = "Автоперевірку вимкнено"

        settings_list.controls = [
            section_title("Автоперевірка"),
            card(
                setting_row("Перевіряти за розкладом",
                            "У фоні, зі сповіщенням про нові версії", auto_switch),
                ft.Text("Як часто", size=13, color=MUTED),
                ft.Row([interval_btn], alignment=ft.MainAxisAlignment.CENTER),
                next_text,
                ft.Divider(height=1, color=BORDER),
                setting_row("Сповіщати про недоступні сайти",
                            "Коли сайт не відповів або версію не знайдено", problems_switch),
            ),
            ft.Container(
                padding=ft.Padding.only(left=4, right=4, top=10),
                content=ft.Text(
                    "Поки автоперевірка увімкнена, у шторці видно тихе сповіщення UpTrack: "
                    "так Android не зупиняє перевірки у фоні. Якщо система все ж закриє "
                    "додаток (наприклад, після змахування зі списку недавніх), прийде "
                    "нагадування, і торкання запустить перевірку. Для надійності вимкніть "
                    "для UpTrack оптимізацію батареї в налаштуваннях Android.",
                    size=12, color=MUTED,
                ),
            ),
            section_title("Сповіщення"),
            card(setting_row("Тестове сповіщення", "Перевірити, що сповіщення приходять",
                             ft.TextButton("Надіслати", on_click=send_test))),
            section_title("Оновлення UpTrack"),
            card(
                ft.Row(spacing=12, controls=[
                    ft.Container(width=40, height=40, border_radius=12, bgcolor=ACCENT_SOFT,
                                 alignment=ft.Alignment.CENTER,
                                 content=ft.Icon(ft.Icons.RADAR_ROUNDED, color=ACCENT, size=22)),
                    ft.Column(spacing=0, expand=True, controls=[
                        ft.Text("UpTrack", size=15, weight=ft.FontWeight.W_700, color=TEXT),
                        ft.Text(f"Версія {VERSION}" + (f" · збірка {BUILD}" if BUILD else ""),
                                size=12, color=MUTED),
                    ]),
                    ft.TextButton("Перевірити", on_click=run_update_check),
                ]),
                *([ft.Text(state["update_msg"], size=13,
                           color=ACCENT if state["update"] else MUTED)]
                  if state["update_msg"] else []),
                *([ft.FilledButton(f"Завантажити {state['update'].version}",
                                   icon=ft.Icons.DOWNLOAD_ROUNDED, on_click=download_update,
                                   style=ft.ButtonStyle(bgcolor=ACCENT, color=BG))]
                  if state["update"] else []),
                ft.Divider(height=1, color=BORDER),
                setting_row("Перевіряти при запуску",
                            "Сповістити, коли вийде нова збірка", updates_switch),
            ),
            ft.Container(
                padding=ft.Padding.only(left=4, right=4, top=10),
                content=ft.Text(
                    "Нова версія встановлюється поверх старої, джерела й історія зберігаються. "
                    "Перевіряє найновіші версії прошивок і програм; усі дані — лише на "
                    "цьому пристрої.",
                    size=12, color=MUTED,
                ),
            ),
        ]

    # ====================== НАВІГАЦІЯ І РЕНДЕР ======================
    versions_view = ft.Column(
        expand=True,
        spacing=0,
        controls=[
            update_banner,
            ft.Container(padding=ft.Padding.symmetric(horizontal=16, vertical=4),
                         content=stats_row),
            ft.Container(padding=ft.Padding.only(left=16, right=16, top=10, bottom=2),
                         content=ft.Row([filter_btn], alignment=ft.MainAxisAlignment.CENTER)),
            versions_list,
        ],
    )
    history_view = ft.Column(expand=True, spacing=0, controls=[history_list])
    sources_view = ft.Column(expand=True, spacing=0, controls=[sources_list])
    settings_view = ft.Column(expand=True, spacing=0, controls=[settings_list])
    views = [versions_view, history_view, sources_view, settings_view]

    def render():
        tab = state["tab"]
        rep = store.last_report
        if tab in (0, 1):
            title_text.value = "UpTrack"
            subtitle.value = (f"Перевірено {human_time(rep.checked_at)}" if rep
                              else f"{len(store.enabled_sources())} джерел")
            header_actions.controls = [share_btn, report_menu]
        elif tab == 2:
            title_text.value = "Джерела"
            subtitle.value = "Що перевіряє UpTrack"
            header_actions.controls = [add_btn, sources_menu]
        else:
            title_text.value = "Налаштування"
            subtitle.value = "Автоперевірка і сповіщення"
            header_actions.controls = []

        render_banner()
        render_versions()
        render_history()
        render_sources()
        render_settings()
        for i, v in enumerate(views):
            v.visible = i == tab
        fab.visible = tab in (0, 1)
        page.update()

    # ====================== ПЕРЕВІРКА ======================
    def set_progress(done: int, total: int):
        progress_bar.value = (done / total) if total else None
        progress_text.value = f"Перевіряю сайти: {done} з {total}"
        page.update()

    async def run_check(e=None, auto: bool = False):
        if state["checking"]:
            return
        sources = store.enabled_sources()
        if not sources:
            notify("Усі джерела вимкнено. Увімкніть хоча б одне на вкладці «Джерела».")
            return
        state["checking"] = True
        fab.disabled = True
        fab.content = "Перевіряю…"
        progress_bar.visible = progress_text.visible = True
        set_progress(0, len({s[1] for s in sources}))

        loop = asyncio.get_running_loop()

        def on_progress(done, total):
            loop.call_soon_threadsafe(set_progress, done, total)

        try:
            report = await asyncio.to_thread(check_all, dict(store.versions), sources, None,
                                             on_progress)
            store.apply(report)
            if auto:
                msg = new_versions_message(report)
                if msg:
                    await notify_system(NOTIF_NEW, *msg, "new")
                if store.settings["notify_problems"]:
                    pmsg = problems_message(report)
                    if pmsg:
                        await notify_system(NOTIF_PROBLEMS, *pmsg, "problems")
            if report.new_count:
                notify(f"Нових версій: {report.new_count}")
            elif report.problem_count == len(report.results):
                notify("Жоден сайт не відповів. Перевірте інтернет.")
            elif not auto:
                notify("Нових версій немає")
        except Exception as ex:  # noqa: BLE001
            logger.exception("Перевірка впала")
            notify(f"Помилка перевірки: {ex}")
        finally:
            state["checking"] = False
            fab.disabled = False
            fab.content = "Перевірити"
            progress_bar.visible = progress_text.visible = False
            render()
            await schedule_reminder()

    async def scheduler_loop():
        """Поки процес живий, раз на хвилину дивиться, чи не час перевіряти."""
        while True:
            await asyncio.sleep(SCHEDULER_TICK)
            try:
                st = store.settings
                last = store.last_report.checked_at if store.last_report else None
                if (st["auto_check"] and not state["checking"]
                        and is_due(last, st["interval_hours"])):
                    logger.info("Автоперевірка за розкладом")
                    await run_check(auto=True)
            except Exception:  # noqa: BLE001 — цикл не повинен падати
                logger.exception("Помилка в розкладі")

    fab = ft.FloatingActionButton(
        content="Перевірити",
        icon=ft.Icons.REFRESH_ROUNDED,
        bgcolor=ACCENT,
        foreground_color=BG,
        on_click=run_check,
    )

    def on_filter(e):
        state["filter"] = (filter_btn.selected or ["all"])[0]
        render()

    filter_btn.on_change = on_filter

    def on_nav(e):
        state["tab"] = e.control.selected_index
        render()

    page.navigation_bar = ft.NavigationBar(
        bgcolor=SURFACE,
        indicator_color=ACCENT_SOFT,
        selected_index=0,
        on_change=on_nav,
        destinations=[
            ft.NavigationBarDestination(icon=ft.Icons.LAYERS_OUTLINED,
                                        selected_icon=ft.Icons.LAYERS_ROUNDED, label="Версії"),
            ft.NavigationBarDestination(icon=ft.Icons.HISTORY_OUTLINED,
                                        selected_icon=ft.Icons.HISTORY_ROUNDED, label="Зміни"),
            ft.NavigationBarDestination(icon=ft.Icons.LIST_ALT_OUTLINED,
                                        selected_icon=ft.Icons.LIST_ALT_ROUNDED, label="Джерела"),
            ft.NavigationBarDestination(icon=ft.Icons.SETTINGS_OUTLINED,
                                        selected_icon=ft.Icons.SETTINGS_ROUNDED,
                                        label="Налаштування"),
        ],
    )
    page.floating_action_button = fab
    page.add(
        ft.SafeArea(
            expand=True,
            content=ft.Column(expand=True, spacing=0, controls=[header, *views]),
        )
    )

    start_tab = os.environ.get("UPTRACK_TAB")
    if start_tab and start_tab.isdigit():
        state["tab"] = int(start_tab)
        page.navigation_bar.selected_index = state["tab"]
    render()

    # Автоперевірка: відновити службу, запустити розклад і перевірити, якщо вже час
    if store.settings["auto_check"]:
        await ensure_channels()
        await start_background()
    page.run_task(scheduler_loop)
    if store.settings["check_updates"] and BUILD:
        page.run_task(run_update_check, None, True)

    last = store.last_report.checked_at if store.last_report else None
    if os.environ.get("UPTRACK_AUTOCHECK") == "1" or (
        store.settings["auto_check"] and is_due(last, store.settings["interval_hours"])
    ):
        await run_check(auto=store.settings["auto_check"])


if __name__ == "__main__":
    ft.run(main)
