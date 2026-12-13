import os

import unicodedata
from sqlalchemy import create_engine
from sqlalchemy.engine import URL
from sqlalchemy.orm import sessionmaker
from tqdm import tqdm

from models.incident import Incident
from models.incident_location import IncidentLocation
from models.charges import Charges
from models.article import Article
from models.incident_judgment import IncidentJudgment  # noqa: F401
from models.incident_disposition import IncidentDisposition  # noqa: F401
from base import Base


DATABASE_NAMES = {
    'test': 'cortlandstandard_test',
    'development': 'cortlandstandard_dev', 'dev': 'cortlandstandard_dev',
    'production': 'cortlandstandard', 'prod': 'cortlandstandard',
}


def get_database_url(environment='development'):
    if environment not in DATABASE_NAMES:
        raise ValueError(f'Unknown database environment: {environment!r}')
    return URL.create(
        'postgresql+psycopg2', username=os.getenv('DATABASE_USERNAME'),
        password=os.getenv('DATABASE_PASSWORD'), host=os.getenv('DATABASE_HOST', 'localhost'),
        port=int(os.getenv('DATABASE_PORT', '5432')), database=DATABASE_NAMES[environment],
    )


def get_database_session(environment='development', create_tables=True):
    DATABASE_URI = get_database_url(environment)

    engine = create_engine(DATABASE_URI, echo=False)
    Session = sessionmaker(bind=engine)
    db_session = Session()
    # create tables if they don't exist
    if create_tables:
        Base.metadata.create_all(engine, Base.metadata.tables.values(), checkfirst=True)

    return db_session, engine


def remove_non_standard_characters(string):
    # Normalize unicode characters
    if string is None:
        return None
    string = unicodedata.normalize('NFKD', string).encode('ascii', 'ignore').decode('ascii')
    # Replace unwanted characters, e.g., line breaks, extra spaces
    string = string.replace("\n", "").replace("\r", "").strip()
    return string


def clean_strings_in_table(environment):
    from models.incident import Incident
    DBsession, engine = get_database_session(environment)
    # get the Incidents table
    incidents = DBsession.query(Incident).all()
    for incident in tqdm(incidents):
        incident.accused_location = remove_non_standard_characters(incident.accused_location)
        incident.charges = remove_non_standard_characters(incident.charges)
        incident.details = remove_non_standard_characters(incident.details)
        incident.legal_actions = remove_non_standard_characters(incident.legal_actions)
        incident.incident_location = remove_non_standard_characters(incident.incident_location)
        DBsession.commit()

    return


if __name__ == "__main__":
    db_session, engine = get_database_session(environment='development')

