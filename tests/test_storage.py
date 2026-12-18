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
