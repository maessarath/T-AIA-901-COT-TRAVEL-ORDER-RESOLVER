from pipeline.contract import DETECTED_LANGS, SUPPORTED_LANGS, ErrorCode, Step, fail, new_request
from pipeline.referential import key, official_name


def test_new_request_shape():
    req = new_request({"type": "text", "text": "x"})
    assert req["status"] == "running" and req["error"] is None and req["trace"] == []
    assert req["id"].startswith("req-")


def test_fail_sets_error_block():
    req = fail(new_request({}), ErrorCode.NOT_TRIP, Step.INTENT, "msg")
    assert req["status"] == "error"
    assert req["error"] == {"code": "NOT_TRIP", "step": 5, "message": "msg"}


def test_languages():
    assert len(DETECTED_LANGS) == 10
    assert set(SUPPORTED_LANGS) == {"fon", "fra", "eng"}


def test_referential_matching():
    assert key("Dassa-Zoumè") == "dassa zoume"
    assert official_name("kotonou") == "Cotonou"
    assert official_name("PORTO NOVO") == "Porto-Novo"
    assert official_name("Lyon") is None
