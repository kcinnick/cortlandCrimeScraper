from types import SimpleNamespace as Row

import pytest

from models.charges import Charges
from police_fire.data_normalization.standardize_charge_catalog import infer_charge_category
from police_fire.utilities.charge_classification import ClassLookup, normalize_charge_class, parse_degree


def test_normalize_charge_class():
    assert normalize_charge_class('felonies') == 'felony'
    assert normalize_charge_class('Misdemeanors') == 'misdemeanor'
    assert normalize_charge_class('weird') == 'uncategorized'
    assert normalize_charge_class(None) is None
    assert Charges(charge_class='violations').charge_class == 'violation'


def test_parse_degree():
    assert parse_degree('Four counts of third-degree possession') == 3
    assert parse_degree('driving while intoxicated') is None


def test_class_lookup_needs_support_and_agreement():
    rows = [Row(crime='Menacing', charge_class='misdemeanors', degree=2) for _ in range(3)]
    rows += [Row(crime='Mixed', charge_class='felonies', degree=None),
             Row(crime='Mixed', charge_class='misdemeanors', degree=None),
             Row(crime='Mixed', charge_class='misdemeanors', degree=None)]
    lookup = ClassLookup(rows)
    assert lookup.charge_class('menacing', 2) == 'misdemeanor'
    assert lookup.charge_class('menacing', 3) == 'misdemeanor'
    assert lookup.charge_class('unseen', 3) is None
    assert lookup.charge_class('Mixed', None) is None


@pytest.mark.parametrize('crime,expected', [
    ('Aggravated unlicensed operation of a motor vehicle', 'Traffic Violations'),
    ('Driving while ability impaired by drugs', 'DUI/DWI'),
    ('Criminal possession of stolen property', 'Theft Charges'),
    ('Criminal possession of a controlled substance', 'Drug Charges'),
    ('Endangering the welfare of a child', 'Violent/Sexual Offenses'),
    ('Criminal mischief', 'Property Offenses'),
    ('Resisting arrest', 'Obstruction/Compliance'),
])
def test_categories(crime, expected):
    assert infer_charge_category(crime, 'misdemeanors') == expected
