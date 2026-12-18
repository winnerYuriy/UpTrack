from uptrack.checker import STATUS_MISSING, STATUS_NEW, CheckReport, CheckResult
from uptrack.storage import Store


def res(name, version, prev, status):
    return CheckResult(name, name, "Програми", "https://x/", version, prev, status)


def test_apply_keeps_known_version_and_history(tmp_path):
    s = Store(tmp_path)
    s.versions = {"php": "8.5.5", "zabbix": "7.4.9"}
    rep = CheckReport(
        "2026-12-18T22:00:00",
        [res("php", "8.5.6", "8.5.5", STATUS_NEW), res("zabbix", None, "7.4.9", STATUS_MISSING)],
    )
    s.apply(rep)

    s2 = Store(tmp_path)
    assert s2.versions == {"php": "8.5.6", "zabbix": "7.4.9"}
    assert s2.history == [{"date": "2026-12-18T22:00:00", "name": "php", "old": "8.5.5", "new": "8.5.6"}]
    assert s2.last_report.results[1].status == STATUS_MISSING


def test_corrupt_file_is_ignored(tmp_path):
    (tmp_path / "uptrack.json").write_text("{not json", encoding="utf-8")
    assert Store(tmp_path).versions == {}


def test_import_versions_txt(tmp_path):
    s = Store(tmp_path)
    n = s.import_versions_txt(
        "Cisco SG250X-24P - 2.5.9.55\n"
        "php - 8.5.5 -- нова версія ---> php - 8.5.6\n"
        "keepass - НЕ ЗНАЙДЕНО\n"
    )
    assert n == 2
    assert s.versions == {"sg250x-24p": "2.5.9.55", "php": "8.5.6"}


from uptrack.sources import SOURCES  # noqa: E402
from uptrack.storage import validate_source  # noqa: E402


def test_sources_default_edit_and_reset(tmp_path):
    s = Store(tmp_path)
    assert len(s.sources) == len(SOURCES)
    edited = s.sources
    edited[0]["enabled"] = False
    edited.append({"name": "nginx", "url": "https://nginx.org/en/download.html",
                   "pattern": r"nginx-(\d+\.\d+\.\d+)", "enabled": True})
    s.set_sources(edited)

    s2 = Store(tmp_path)
    names = [x[0] for x in s2.enabled_sources()]
    assert SOURCES[0][0] not in names and "nginx" in names
    s2.reset_sources()
    assert len(Store(tmp_path).enabled_sources()) == len(SOURCES)


def test_settings_persist_and_bad_interval_falls_back(tmp_path):
    s = Store(tmp_path)
    s.update_settings(auto_check=True, interval_hours=6, unknown=1)
    s2 = Store(tmp_path)
    assert s2.settings["auto_check"] is True and s2.settings["interval_hours"] == 6
    assert "unknown" not in s2.settings
    s2.update_settings(interval_hours=7)
    assert Store(tmp_path).settings["interval_hours"] == 12


def test_validate_source():
    ok = validate_source("nginx", "https://nginx.org/", r"nginx-(\d+\.\d+)", ["php"])
    assert ok is None
    assert validate_source("", "https://a.b/", None, []) == "Вкажіть назву"
    assert "вже є" in validate_source("PHP", "https://a.b/", None, ["php"])
    assert "http" in validate_source("x", "ftp://a.b/", None, [])
    assert "шаблоні" in validate_source("x", "https://a.b/", "(", [])
    assert "групи" in validate_source("x", "https://a.b/", r"(\d)\.(\d)", [])
    assert "«" in validate_source("a - b", "https://a.b/", None, [])
