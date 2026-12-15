"""The per-build HTTP profile (item #4)."""

from backend.routes.build import HTTP_PROFILE_URIS, clean_http_profile


def test_unknown_uris_fall_back_to_the_served_set():
    hp = clean_http_profile({"uris": ["/nope", "/elsewhere"]})
    assert hp["uris"] == list(HTTP_PROFILE_URIS)


def test_known_uris_are_kept_in_order():
    hp = clean_http_profile({"uris": ["/api/sync", "/api/report"]})
    assert hp["uris"] == ["/api/sync", "/api/report"]


def test_body_encoding_is_limited_to_two_values():
    assert clean_http_profile({"body_encoding": "gzip"})["body_encoding"] == "raw"
    assert clean_http_profile({"body_encoding": "base64"})["body_encoding"] == "base64"


def test_header_names_cannot_inject_a_second_header():
    hp = clean_http_profile({"headers": {"X-Ok": "1", "Bad Name": "x", "Inj\r\nX": "y"}})
    assert hp["headers"] == {"X-Ok": "1"}


def test_long_values_are_cut():
    hp = clean_http_profile({"user_agent": "A" * 500, "cookie": "c" * 500})
    assert len(hp["user_agent"]) == 200 and len(hp["cookie"]) == 300


def test_empty_profile_stays_empty():
    assert clean_http_profile(None) == {}
    assert clean_http_profile({}) == {}
