from sqlalchemy import Column, Integer, String, Date, ForeignKey
from sqlalchemy.orm import validates

from base import Base
from police_fire.utilities.charge_classification import normalize_charge_class


class Charges(Base):
    __tablename__ = 'charges'
    __table_args__ = {'schema': 'public'}

    id = Column(Integer, primary_key=True, autoincrement=True)
    charge_description = Column(String)
    category = Column(String)
    crime = Column(String)
    charge_class = Column(String)  # felony, misdemeanor, violation, traffic_infraction, uncategorized
    degree = Column(Integer, nullable=True)
    charged_name = Column(String, nullable=True)
    counts = Column(Integer, nullable=True)

    incident_id = Column(Integer, ForeignKey('public.incident.id'))

    @validates('charge_class')
    def _normalize_class(self, _key, value):
        return normalize_charge_class(value)

    def __str__(self):
        return f'{self.charged_name}, {self.charge_description}, {self.charge_class}, {self.degree}, {self.counts}, {self.incident_id}'
