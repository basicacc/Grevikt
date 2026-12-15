"""Tier vs permission-template naming.

A tier is a commercial plan (starter/basic/pro/elite). A template is a build
capability preset (windows_only, all_platforms, …). They are different axes.
Writing a template into the tier column used to succeed and silently degrade the
user to `basic` limits while the UI showed a plan-looking name.
"""

import pytest

from backend.database import TIER_LIMITS, PERM_TEMPLATES
from backend.license import canonical_tier


def test_canonical_tier_accepts_real_plans():
    for tier in ("starter", "basic", "pro", "elite"):
        assert canonical_tier(tier) == tier
        assert canonical_tier(tier.upper()) == tier


def test_legacy_aliases_map_to_real_plans():
    assert canonical_tier("standard") == "basic"
    assert canonical_tier("enterprise") == "elite"


def test_blank_tier_falls_back_to_default():
    assert canonical_tier(None) == "basic"
    assert canonical_tier("") == "basic"
    assert canonical_tier("   ") == "basic"
    assert canonical_tier(None, default="pro") == "pro"


@pytest.mark.parametrize("template", sorted(PERM_TEMPLATES))
def test_template_names_are_never_tiers(template):
    """The core regression: a template name must not be accepted as a tier."""
    with pytest.raises(ValueError):
        canonical_tier(template)


def test_unknown_tier_is_rejected():
    with pytest.raises(ValueError):
        canonical_tier("platinum")
    with pytest.raises(ValueError):
        canonical_tier("'; drop table licenses; --")


def test_every_tier_has_limits():
    for tier in TIER_LIMITS:
        assert isinstance(TIER_LIMITS[tier], dict) and TIER_LIMITS[tier]
