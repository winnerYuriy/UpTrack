from uptrack.parsers import find_latest_version


def test_mikrotik_plain_text():
    assert find_latest_version("7.22.3 1765432100", "mikrotik", None) == "7.22.3"


def test_fedora_first_not_eol():
    js = '{"result": {"releases": [{"name": "45", "isEol": false}, {"name": "44", "isEol": false}]}}'
    assert find_latest_version(js, "fedora", None) == "45"


def test_catalyst_picks_highest_e():
    html = "Recommended 15.2(7)E12 ... also 15.2(7)E13 and 15.2(7)E9"
    assert find_latest_version(html, "catalyst1000", None) == "15.2(7)E13"


def test_sg250x_software_version():
    html = "Software Version 2.5.9.54 ... Software Version 2.5.9.55"
    assert find_latest_version(html, "SG250X-24P", None) == "2.5.9.55"


def test_isr1100_suffix_versions():
    html = "Cisco IOS XE 17.9.7b ... IOS XE 17.9.9 ... IOS XE 17.9.8a"
    assert find_latest_version(html, "ISR1100-Cupertino", None) == "17.9.9"


def test_grandstream_uses_model_context():
    html = (
        "<tr><td>GXP2140</td><td>1.0.11.106</td></tr>"
        + "x" * 3000
        + "<tr><td>GXW4248</td><td>1.0.33.3</td></tr>"
    )
    assert find_latest_version(html, "GXP2140", None) == "1.0.11.106"
    assert find_latest_version(html, "GXW4248", None) == "1.0.33.3"


def test_generic_pattern_with_prefix_filter():
    html = "Python 3.14.5 Python 3.13.9 Python 2.7.18"
    pattern = r"(?:Python[-\s]|Python\s+)(\d+\.\d+\.\d+)"
    assert find_latest_version(html, "python", pattern) == "3.14.5"


def test_empty_html_returns_none():
    assert find_latest_version(None, "php", None) is None
    assert find_latest_version("", "php", None) is None
