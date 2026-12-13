from models.charges import Charges
from police_fire.data_normalization.standardize_charge_catalog import (
    infer_charge_category,
    infer_lifecycle_state,
    standardize_charge_name,
    standardize_charges,
)
from police_fire.test_database import setup_database


def test_standardize_charge_name_applies_canonical_mapping():
    assert standardize_charge_name('DWI') == 'Driving while intoxicated'


def test_infer_charge_category_uses_keywords_before_defaults():
    assert infer_charge_category('Driving while intoxicated', 'misdemeanor') == 'DUI/DWI'
    assert infer_charge_category('Failure to use designated lane', 'traffic_infraction') == 'Traffic Violations'


def test_standardize_charges_preview_reports_updates_without_writes(setup_database):
    setup_database.add(Charges(crime='DWI', charge_class='misdemeanor', charged_name='Test Person', incident_id=1))
    setup_database.commit()

    report = standardize_charges(setup_database, apply=False)

    assert report['updated_names'] == 1
    assert setup_database.query(Charges).first().crime == 'DWI'


def test_standardize_charges_apply_updates_and_removes_duplicates(setup_database):
    setup_database.add_all([
        Charges(crime='DWI', charge_description='DWI', charge_class='misdemeanor', charged_name='Test Person', incident_id=1),
        Charges(crime='Driving while intoxicated', charge_description='DWI', charge_class='misdemeanor', charged_name='Test Person', incident_id=1),
    ])
    setup_database.commit()

    report = standardize_charges(setup_database, apply=True)

    assert report['duplicates_found'] == 1
    rows = setup_database.query(Charges).all()
    assert len(rows) == 1
    assert rows[0].crime == 'Driving while intoxicated'
    assert rows[0].category == 'DUI/DWI'


def test_infer_lifecycle_state_detects_progression_keywords():
    assert infer_lifecycle_state('John was arrested for DWI') == 'arrested'
    assert infer_lifecycle_state('John pleaded guilty to DWI') == 'pleaded'
    assert infer_lifecycle_state('John was convicted of DWI') == 'convicted'


def test_standardize_charges_apply_promotes_lifecycle_stage(setup_database):
    setup_database.add_all([
        Charges(crime='Driving while intoxicated', charge_description='John was arrested for DWI', charge_class='misdemeanor', charged_name='John Doe', incident_id=1),
        Charges(crime='Driving while intoxicated', charge_description='John was convicted of DWI', charge_class='misdemeanor', charged_name='John Doe', incident_id=1),
    ])
    setup_database.commit()

    report = standardize_charges(setup_database, apply=True)

    assert report['duplicates_found'] == 1
    assert report['lifecycle_promotions'] == 1
    rows = setup_database.query(Charges).all()
    assert len(rows) == 1
    assert 'convicted' in rows[0].charge_description.lower()


def test_standardize_charges_keeps_conflicting_terminal_outcomes(setup_database):
    setup_database.add_all([
        Charges(crime='Driving while intoxicated', charge_description='John was convicted of DWI', charge_class='misdemeanor', charged_name='John Doe', incident_id=1),
        Charges(crime='Driving while intoxicated', charge_description='John had the DWI dismissed', charge_class='misdemeanor', charged_name='John Doe', incident_id=1),
    ])
    setup_database.commit()

    report = standardize_charges(setup_database, apply=True)

    assert report['duplicates_found'] == 0
    assert report['conflicts_kept'] == 1
    rows = setup_database.query(Charges).all()
    assert len(rows) == 2


