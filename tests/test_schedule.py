from datetime import datetime

from uptrack.checker import STATUS_ERROR, STATUS_NEW, STATUS_SAME, CheckReport, CheckResult
from uptrack.schedule import is_due, new_versions_message, next_due, problems_message

NOW = datetime(2026, 12, 18, 23, 0)


def test_due():
    assert is_due(None, 12, NOW)
    assert not is_due("2026-12-18T12:00:00", 12, NOW)
    assert is_due("2026-12-18T10:59:00", 12, NOW)
    assert next_due("2026-12-18T12:00:00", 6, NOW) == datetime(2026, 12, 18, 18, 0)
    assert is_due("garbage", 6, NOW)


def r(name, ver, prev, status):
    return CheckResult(name, name, "Програми", "https://x/", ver, prev, status)


def test_messages():
    rep = CheckReport("x", [r("php", "8.5.6", "8.5.5", STATUS_NEW), r("zabbix", "7.4", "7.4", STATUS_SAME)])
    assert new_versions_message(rep) == ("Нова версія", "php 8.5.5 → 8.5.6")
    assert problems_message(rep) is None
    many = CheckReport("x", [r(f"s{i}", "2", "1", STATUS_NEW) for i in range(6)])
    title, body = new_versions_message(many)
    assert title == "Нових версій: 6" and body.endswith("і ще 2")
    bad = CheckReport("x", [r("cisco", None, None, STATUS_ERROR)])
    assert problems_message(bad) == ("Не вдалося перевірити: 1", "cisco")
    assert new_versions_message(bad) is None
