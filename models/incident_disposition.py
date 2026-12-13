from datetime import datetime

from sqlalchemy import Column, Date, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint

from base import Base

DISPOSITIONS = ('pending', 'convicted', 'plea', 'dismissed', 'acquitted', 'sentenced', 'other')


class IncidentDisposition(Base):
    """Case outcome for an incident, from a manual/CSV import or extracted from a news article."""
    __tablename__ = 'incident_disposition'
    __table_args__ = (UniqueConstraint('incident_id', 'disposition', 'disposition_date', 'source_url',
                                       name='uq_incident_disposition_event'),
                      {'schema': 'public'})

    id = Column(Integer, primary_key=True, autoincrement=True)
    incident_id = Column(Integer, ForeignKey('public.incident.id', ondelete='CASCADE'),
                         nullable=False, index=True)
    disposition = Column(String, nullable=False)
    disposition_date = Column(Date)
    court = Column(String)
    sentence = Column(String)
    notes = Column(Text)
    source = Column(String, nullable=False)  # manual | csv | article
    source_url = Column(String, nullable=False, default='')
    evidence = Column(Text)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
