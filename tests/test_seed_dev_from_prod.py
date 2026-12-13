import pytest

from scripts.seed_dev_from_prod import assert_safe_targets


@pytest.mark.parametrize('target', ['production', 'prod'])
def test_refuses_production_target(target):
    with pytest.raises(ValueError):
        assert_safe_targets('production', target)


def test_refuses_same_database():
    with pytest.raises(ValueError):
        assert_safe_targets('dev', 'development')


def test_allows_dev_target():
    assert_safe_targets('production', 'development')
