"""UpTrack — екран додатка (Flet).

Ядро перевірки лежить у пакеті uptrack; тут лише інтерфейс.
"""

from __future__ import annotations

import asyncio
import logging
import os
from datetime import datetime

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
)
from uptrack.sources import SOURCES
from uptrack.storage import Store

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
WARN_SOFT = "#3A2B10"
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

logger = logging.getLogger("uptrack")


def human_time(iso: str) -> str:
    try:
        dt = datetime.fromisoformat(iso)
    except (TypeError, ValueError):
        return iso or ""
    now = datetime.now()
    hm = dt.strftime("%H:%M")
    if dt.date() == now.date():
        return f"сьогодні о {hm}"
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
    from uptrack.checker import CheckResult, display_name_of, group_of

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


async def main(page: ft.Page) -> None:
    store = Store()
    setup_logging(store)

    page.title = "UpTrack"
    page.bgcolor = BG
    page.padding = 0
    page.theme_mode = ft.ThemeMode.DARK
    page.dark_theme = ft.Theme(color_scheme_seed=ACCENT, use_material3=True)
    page.theme = page.dark_theme

    if os.environ.get("UPTRACK_DEMO") == "1":
        store.last_report = demo_report()

    state = {"checking": False, "filter": "all", "tab": 0}

    # ---------- шапка ----------
    subtitle = ft.Text("", size=13, color=MUTED)
    progress_bar = ft.ProgressBar(value=0, color=ACCENT, bgcolor=SURFACE_HI, bar_height=4,
                                  border_radius=4, visible=False)
    progress_text = ft.Text("", size=12, color=MUTED, visible=False)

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
    history_list = ft.ListView(expand=True, spacing=6,
                               padding=ft.Padding.only(left=16, right=16, top=8, bottom=96))

    header = ft.Container(
        padding=ft.Padding.only(left=20, right=12, top=12, bottom=8),
        content=ft.Column(
            spacing=10,
            controls=[
                ft.Row(
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    controls=[
                        ft.Column(
                            spacing=0,
                            controls=[
                                ft.Text("UpTrack", size=26, weight=ft.FontWeight.W_800, color=TEXT),
                                subtitle,
                            ],
                        ),
                        ft.Row(spacing=0, controls=[]),  # заповнюється нижче
                    ],
                ),
                progress_bar,
                progress_text,
            ],
        ),
    )

    # ---------- дії ----------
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

    def notify(msg: str):
        page.show_dialog(ft.SnackBar(ft.Text(msg), bgcolor=SURFACE_HI))

    def show_about(e=None):
        page.show_dialog(
            ft.AlertDialog(
                title=ft.Text("UpTrack"),
                content=ft.Text(
                    f"Версія {__version__}\n\n"
                    f"Перевіряє {len(SOURCES)} джерел: прошивки Cisco, Grandstream, MikroTik "
                    "і програми. Дані зберігаються лише на телефоні.",
                    color=MUTED,
                ),
                actions=[ft.TextButton("Закрити", on_click=lambda e: page.pop_dialog())],
            )
        )

    menu = ft.PopupMenuButton(
        icon=ft.Icons.MORE_VERT_ROUNDED,
        icon_color=MUTED,
        items=[
            ft.PopupMenuItem(content="Копіювати звіт", icon=ft.Icons.CONTENT_COPY_ROUNDED,
                             on_click=copy_report),
            ft.PopupMenuItem(content="Імпорт versions.txt", icon=ft.Icons.UPLOAD_FILE_ROUNDED,
                             on_click=import_versions),
            ft.PopupMenuItem(content="Про додаток", icon=ft.Icons.INFO_OUTLINE_ROUNDED,
                             on_click=show_about),
        ],
    )
    header.content.controls[0].controls[1].controls = [
        ft.IconButton(ft.Icons.SHARE_ROUNDED, icon_color=MUTED, tooltip="Поділитися",
                      on_click=share_report),
        menu,
    ]

    # ---------- побудова списків ----------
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

        url = r.url

        async def on_tap(e, url=url):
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
                controls=[
                    ft.Column(spacing=3, expand=True, controls=[title_row, sub]),
                    trailing,
                ],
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
                        f"Натисніть «Перевірити», і UpTrack обійде {len(SOURCES)} джерел: "
                        "прошивки Cisco, Grandstream, MikroTik і програми.",
                        size=14, color=MUTED, text_align=ft.TextAlign.CENTER,
                    ),
                ],
            ),
        )

    def render_versions():
        rep = store.last_report
        if rep is None:
            subtitle.value = f"{len(SOURCES)} джерел"
            stats_row.controls = []
            filter_btn.visible = False
            versions_list.controls = [empty_state()]
            return

        subtitle.value = f"Перевірено {human_time(rep.checked_at)}"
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

    def render():
        render_versions()
        render_history()
        versions_view.visible = state["tab"] == 0
        history_view.visible = state["tab"] == 1
        page.update()

    # ---------- перевірка ----------
    def set_progress(done: int, total: int):
        progress_bar.value = (done / total) if total else None
        progress_text.value = f"Перевіряю сайти: {done} з {total}"
        page.update()

    async def run_check(e=None):
        if state["checking"]:
            return
        state["checking"] = True
        fab.disabled = True
        fab.content = "Перевіряю…"
        progress_bar.visible = progress_text.visible = True
        set_progress(0, len({s[1] for s in SOURCES}))

        loop = asyncio.get_running_loop()

        def on_progress(done, total):
            loop.call_soon_threadsafe(set_progress, done, total)

        try:
            report = await asyncio.to_thread(check_all, dict(store.versions), None, None, on_progress)
            store.apply(report)
            if report.new_count:
                notify(f"Нових версій: {report.new_count}")
            elif report.problem_count == len(report.results):
                notify("Жоден сайт не відповів. Перевірте інтернет.")
            else:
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

    versions_view = ft.Column(
        expand=True,
        spacing=0,
        controls=[
            ft.Container(padding=ft.Padding.symmetric(horizontal=16, vertical=4), content=stats_row),
            ft.Container(padding=ft.Padding.only(left=16, right=16, top=10, bottom=2),
                         content=ft.Row([filter_btn], alignment=ft.MainAxisAlignment.CENTER)),
            versions_list,
        ],
    )
    history_view = ft.Column(expand=True, spacing=0, controls=[history_list], visible=False)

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
        ],
    )
    page.floating_action_button = fab
    page.add(
        ft.SafeArea(
            expand=True,
            content=ft.Column(expand=True, spacing=0,
                              controls=[header, versions_view, history_view]),
        )
    )
    render()

    if os.environ.get("UPTRACK_AUTOCHECK") == "1":
        await run_check()


if __name__ == "__main__":
    ft.run(main)
