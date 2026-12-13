from sqlalchemy import Column, Integer, String, Date, ForeignKey
from sqlalchemy.orm import validates

from base import Base
from police_fire.utilities.sentinels import clean_placeholder


class Incident(Base):
    __tablename__ = 'incident'
    __table_args__ = {'schema': 'public'}

    id = Column(Integer, primary_key=True, autoincrement=True)
    incident_reported_date = Column(Date)
    accused_name = Column(String)
    accused_age = Column(String, nullable=True)
    accused_location = Column(String)
    charges = Column(String)
    spellchecked_charges = Column(String, nullable=True)
    details = Column(String)
    legal_actions = Column(String)
    incident_date = Column(Date, nullable=True)
    # TODO: spin out incident locations to separate table
    incident_location = Column(String, nullable=True)
    incident_location_lat = Column(String, nullable=True)
    incident_location_lng = Column(String, nullable=True)
    incident_location_id = Column(Integer, ForeignKey('public.incident_location.id'), nullable=True)
    article_id = Column(Integer, ForeignKey('public.article.id'), nullable=True, index=True)

    cortlandStandardSource = Column(String)
    cortlandVoiceSource = Column(String)
    cortlandCountySheriffSource = Column(String)

    @validates('incident_location', 'accused_age', 'accused_location')
    def _store_placeholders_as_null(self, _key, value):
        return clean_placeholder(value)

    def __str__(self):
        return f'{self.incident_reported_date} - {self.accused_name} - {self.accused_age} - {self.accused_location} - {self.charges} - {self.details} - {self.legal_actions} - {self.incident_date}'
