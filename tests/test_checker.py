import requests

from uptrack import checker
from uptrack.checker import (
    STATUS_ERROR,
    STATUS_FIRST,
    STATUS_MISSING,
    STATUS_NEW,
    STATUS_SAME,
    check_all,
    format_report,
)


class FakeResponse:
    def __init__(self, text, status=200):
        self.text = text
        self.status_code = status

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.exceptions.HTTPError(f"{self.status_code}", response=self)


class FakeSession:
    def __init__(self, pages):
        self.pages = pages

    def get(self, url, headers=None, timeout=None):
        value = self.pages[url]
        if isinstance(value, Exception):
            raise value
        if isinstance(value, int):
            return FakeResponse("", value)
        return FakeResponse(value)


SOURCES = [
    ("mikrotik", "https://m/", None),
    ("python", "https://py/", r"Python\s+(\d+\.\d+\.\d+)"),
    ("php", "https://php/", r"PHP\s+(\d+\.\d+\.\d+)"),
    ("putty", "https://putty/", r"version\s+(\d+\.\d+)"),
    ("CBS220-24P-4G", "https://cisco/", None),
]


def run(previous, monkeypatch):
    monkeypatch.setattr(checker, "REQUEST_DELAY", 0)
    session = FakeSession(
        {
            "https://m/": "7.22.3 stable",
            "https://py/": "Python 3.14.5",
            "https://php/": "no versions here",
            "https://putty/": requests.exceptions.ConnectionError("down"),
            "https://cisco/": 503,
        }
    )
    progress = []
    rep = check_all(previous, SOURCES, session, lambda d, t: progress.append((d, t)))
    return rep, progress


def test_statuses_and_progress(monkeypatch):
    rep, progress = run({"mikrotik": "7.22.2", "python": "3.14.5"}, monkeypatch)
    by = {r.name: r for r in rep.results}
    assert by["mikrotik"].status == STATUS_NEW
    assert by["mikrotik"].previous == "7.22.2"
    assert by["python"].status == STATUS_SAME
    assert by["php"].status == STATUS_MISSING
    assert by["putty"].status == STATUS_ERROR
    assert by["putty"].error == "Немає з'єднання"
    assert by["CBS220-24P-4G"].status == STATUS_ERROR
    assert by["CBS220-24P-4G"].error == "Помилка сайту (HTTP 503)"
    assert by["CBS220-24P-4G"].group == "Cisco"
    assert by["CBS220-24P-4G"].display_name == "Cisco CBS220-24P-4G"
    assert progress[0] == (0, 5) and progress[-1] == (5, 5)
    assert rep.new_count == 1 and rep.problem_count == 3


def test_first_run(monkeypatch):
    rep, _ = run({}, monkeypatch)
    assert {r.name: r.status for r in rep.results}["python"] == STATUS_FIRST


def test_format_report_matches_versions_txt(monkeypatch):
    rep, _ = run({"mikrotik": "7.22.2"}, monkeypatch)
    text = format_report(rep)
    assert "mikrotik - 7.22.2 -- нова версія ---> mikrotik - 7.22.3" in text
    assert "php - НЕ ЗНАЙДЕНО" in text
    assert "Cisco CBS220-24P-4G - НЕ ЗНАЙДЕНО" in text


def test_groups():
    assert checker.group_of("GXW4216v2") == "Grandstream"
    assert checker.group_of("winbox") == "MikroTik"
    assert checker.group_of("zabbix") == "Програми"
    assert checker.group_of("catalyst1000") == "Cisco"
