"""Stop switch: platform-wide and per campaign."""

import pytest

from backend import killswitch


@pytest.fixture(autouse=True)
def clean():
    killswitch.reset()
    yield
    killswitch.reset()


def test_off_by_default():
    assert killswitch.is_blocked(None) is False
    assert killswitch.is_blocked("camp1") is False
    killswitch.guard("camp1")            # must not raise


def test_global_switch_blocks_every_campaign():
    killswitch.set_global(True, "exercise over", "alice")
    assert killswitch.is_blocked(None) is True
    assert killswitch.is_blocked("camp1") is True
    with pytest.raises(killswitch.SwitchOn) as e:
        killswitch.guard("camp1")
    assert "exercise over" in str(e.value)


def test_campaign_switch_blocks_only_that_campaign():
    killswitch.set_campaign("camp1", True, "paused", "bob")
    assert killswitch.is_blocked("camp1") is True
    assert killswitch.is_blocked("camp2") is False
    assert killswitch.is_blocked(None) is False
    killswitch.guard("camp2")            # must not raise
    with pytest.raises(killswitch.SwitchOn):
        killswitch.guard("camp1")


def test_switch_off_again():
    killswitch.set_global(True, "x", "alice")
    killswitch.set_global(False, "", "alice")
    assert killswitch.is_blocked(None) is False


def test_status_shape():
    killswitch.set_campaign("camp1", True, "paused", "bob")
    s = killswitch.status()
    assert s["global"]["on"] is False
    assert s["campaigns"]["camp1"]["on"] is True
    assert s["campaigns"]["camp1"]["reason"] == "paused"
    assert s["campaigns"]["camp1"]["by"] == "bob"
    assert s["active"] is False


def test_reason_is_trimmed_to_200_chars():
    killswitch.set_global(True, "x" * 500, "alice")
    assert len(killswitch.status()["global"]["reason"]) == 200


def test_campaign_id_is_required():
    with pytest.raises(ValueError):
        killswitch.set_campaign("", True)
