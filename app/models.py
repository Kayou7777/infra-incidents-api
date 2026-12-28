from datetime import datetime, timezone
from sqlalchemy import DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Equipement(Base):
    __tablename__ = "equipements"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    nom: Mapped[str] = mapped_column(String(100), index=True)
    type_equipement: Mapped[str] = mapped_column(String(50))
    client: Mapped[str] = mapped_column(String(100), index=True)
    adresse_ip: Mapped[str] = mapped_column(String(45), unique=True)
    statut: Mapped[str] = mapped_column(String(20), default="en_ligne")

    incidents: Mapped[list["Incident"]] = relationship(
        back_populates="equipement", cascade="all, delete-orphan"
    )


class Incident(Base):
    __tablename__ = "incidents"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    equipement_id: Mapped[int] = mapped_column(
        ForeignKey("equipements.id", ondelete="CASCADE")
    )
    titre: Mapped[str] = mapped_column(String(150))
    description: Mapped[str | None] = mapped_column(Text, default=None)
    gravite: Mapped[str] = mapped_column(String(20))
    statut: Mapped[str] = mapped_column(String(20), default="ouvert")
    cree_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    equipement: Mapped["Equipement"] = relationship(back_populates="incidents")