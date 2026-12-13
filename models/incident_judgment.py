from datetime import datetime

from sqlalchemy import Column, DateTime, Float, ForeignKey, Integer, String, Text

from base import Base


class IncidentJudgment(Base):
    """Latest LLM-judge result per incident (re-judging replaces it)."""
    __tablename__ = 'incident_judgment'
    __table_args__ = {'schema': 'public'}

    id = Column(Integer, primary_key=True, autoincrement=True)
    incident_id = Column(Integer, ForeignKey('public.incident.id', ondelete='CASCADE'),
                         nullable=False, unique=True)
    article_id = Column(Integer, ForeignKey('public.article.id'), nullable=True, index=True)
    verdict = Column(String, nullable=False)
    confidence = Column(Float, nullable=False)
    field_checks = Column(Text)
    issues = Column(Text)
    evidence = Column(Text)
    model = Column(String)
    judged_at = Column(DateTime, nullable=False, default=datetime.utcnow)
