import pytest

from fabricwise.policies.registry import RuleRegistry, default_registry


def test_fixed_registry():
    registry = default_registry()
    assert len(registry.rules) == 13
    assert len({r.id for r in registry.rules}) == 13
    assert all(r.description and r.requirement_ids for r in registry.rules)


def test_duplicate_rule():
    rule = default_registry().rules[0]
    with pytest.raises(ValueError, match="Duplicate rule ID"):
        RuleRegistry([rule, rule])
