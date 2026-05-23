from datetime import datetime
from enum import Enum

from sqlalchemy import (
    BigInteger,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class LeadStatus(str, Enum):
    found = "found"
    email_found = "email_found"
    email_verified = "email_verified"
    email_invalid = "email_invalid"
    contacted = "contacted"
    replied = "replied"
    not_interested = "not_interested"
    converted = "converted"


class OutreachStatus(str, Enum):
    pending = "pending"
    sent = "sent"
    opened = "opened"
    replied = "replied"
    bounced = "bounced"
    unsubscribed = "unsubscribed"


class Company(Base):
    __tablename__ = "companies"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    name: Mapped[str] = mapped_column(String(500), nullable=False)
    address: Mapped[str | None] = mapped_column(String(1000))
    city: Mapped[str | None] = mapped_column(String(200))
    region: Mapped[str | None] = mapped_column(String(200))
    category: Mapped[str | None] = mapped_column(String(300))
    website: Mapped[str | None] = mapped_column(String(500))
    phone: Mapped[str | None] = mapped_column(String(100))
    description: Mapped[str | None] = mapped_column(Text)
    source: Mapped[str | None] = mapped_column(String(100))  # "2gis", "scrapio", etc.
    external_id: Mapped[str | None] = mapped_column(String(200))  # id from source
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    leads: Mapped[list["Lead"]] = relationship("Lead", back_populates="company")


class Lead(Base):
    __tablename__ = "leads"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id"), nullable=False)
    email: Mapped[str] = mapped_column(String(500), nullable=False)
    email_score: Mapped[float | None] = mapped_column(Float)  # Hunter confidence 0-100
    status: Mapped[str] = mapped_column(String(50), default=LeadStatus.found)
    source: Mapped[str | None] = mapped_column(String(100))
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )

    company: Mapped["Company"] = relationship("Company", back_populates="leads")
    outreaches: Mapped[list["Outreach"]] = relationship("Outreach", back_populates="lead")


class Outreach(Base):
    __tablename__ = "outreaches"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    lead_id: Mapped[int] = mapped_column(ForeignKey("leads.id"), nullable=False)
    subject: Mapped[str | None] = mapped_column(String(500))
    body: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(50), default=OutreachStatus.pending)
    gmass_campaign_id: Mapped[str | None] = mapped_column(String(200))
    sent_at: Mapped[datetime | None] = mapped_column(DateTime)
    replied_at: Mapped[datetime | None] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    lead: Mapped["Lead"] = relationship("Lead", back_populates="outreaches")
    conversations: Mapped[list["Conversation"]] = relationship(
        "Conversation", back_populates="outreach"
    )


class Conversation(Base):
    __tablename__ = "conversations"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    outreach_id: Mapped[int] = mapped_column(ForeignKey("outreaches.id"), nullable=False)
    direction: Mapped[str] = mapped_column(String(10))  # "in" or "out"
    content: Mapped[str | None] = mapped_column(Text)
    timestamp: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    outreach: Mapped["Outreach"] = relationship("Outreach", back_populates="conversations")
