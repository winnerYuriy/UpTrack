import pytest

from uptrack import updater
from uptrack.updater import UpdateError, check_for_update, pick_latest

RELEASES = [
    {"tag_name": "build-4", "name": "UpTrack 0.2.4", "html_url": "https://g/r/4", "body": "notes",
     "assets": [{"name": "UpTrack-0.2.4-arm64-v8a.apk", "browser_download_url": "https://d/4a"},
                {"name": "UpTrack-0.2.4-armeabi-v7a.apk", "browser_download_url": "https://d/4b"}]},
    {"tag_name": "build-2", "name": "UpTrack 0.1.2", "assets": []},
    {"tag_name": "build-9", "draft": True, "assets": []},
    {"tag_name": "v1.0", "assets": []},
]


def test_pick_latest_by_abi():
    info = pick_latest(RELEASES, "armeabi-v7a")
    assert (info.build, info.version, info.apk_url) == (4, "0.2.4", "https://d/4b")
    assert pick_latest(RELEASES, "arm64-v8a").apk_url == "https://d/4a"
    assert pick_latest([], "arm64-v8a") is None


class Resp:
    def __init__(self, code, data=None):
        self.status_code, self._d = code, data

    def json(self):
        return self._d


class Sess:
    def __init__(self, resp):
        self.resp = resp

    def get(self, *a, **k):
        return self.resp


def test_check_newer_and_same():
    assert check_for_update(3, Sess(Resp(200, RELEASES))).build == 4
    assert check_for_update(4, Sess(Resp(200, RELEASES))) is None


def test_private_repo_error():
    with pytest.raises(UpdateError, match="приватний"):
        check_for_update(1, Sess(Resp(404)))


def test_default_build_is_int():
    assert isinstance(updater.BUILD, int)
