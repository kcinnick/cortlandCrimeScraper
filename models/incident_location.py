from sqlalchemy import Column, Integer, String, DateTime, func

from base import Base


class IncidentLocation(Base):
    __tablename__ = 'incident_location'
    __table_args__ = {'schema': 'public'}

    id = Column(Integer, primary_key=True, autoincrement=True)
    location_text = Column(String, nullable=False)
    location_text_normalized = Column(String, nullable=False, unique=True, index=True)
    latitude = Column(String, nullable=True)
    longitude = Column(String, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
