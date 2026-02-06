from sqlalchemy import Column, Integer, String, Text, Date, DateTime, Float, ForeignKey
from sqlalchemy.orm import relationship
from database import Base
from datetime import datetime

class Paper(Base):
    __tablename__ = "papers"
    
    id = Column(Integer, primary_key=True, index=True)
    arxiv_id = Column(String, unique=True, index=True)
    title = Column(String, index=True)
    authors = Column(Text)
    abstract = Column(Text)
    published_date = Column(Date)
    categories = Column(String)
    pdf_url = Column(String)
    fetched_date = Column(Date, index=True)
    created_at = Column(DateTime, default=datetime.now)
    
    feedback = relationship("UserFeedback", back_populates="paper")

class UserPreference(Base):
    __tablename__ = "user_preferences"
    
    id = Column(Integer, primary_key=True, index=True)
    key = Column(String, unique=True, index=True)
    value = Column(Text)
    created_at = Column(DateTime, default=datetime.now)
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now)

class UserFeedback(Base):
    __tablename__ = "user_feedback"
    
    id = Column(Integer, primary_key=True, index=True)
    paper_id = Column(Integer, ForeignKey("papers.id"), index=True)
    feedback_type = Column(String, index=True)  # 'like', 'dislike', 'save', 'skip'
    created_at = Column(DateTime, default=datetime.now)
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now)
    
    paper = relationship("Paper", back_populates="feedback")
