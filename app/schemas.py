from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, IPvAnyAddress

TypeEquipement = Literal["wifi", "voip", "switch", "serveur"]
StatutEquipement = Literal["en_ligne", "degrade", "hors_ligne"]
GraviteIncident = Literal["basse", "moyenne", "critique"]
StatutIncident = Literal["ouvert", "en_cours", "resolu"]


class EquipementCreate(BaseModel):
    nom: str = Field(min_length=2, max_length=100)
    type_equipement: TypeEquipement
    client: str = Field(min_length=2, max_length=100)
    adresse_ip: IPvAnyAddress


class EquipementRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nom: str
    type_equipement: TypeEquipement
    client: str
    adresse_ip: str
    statut: StatutEquipement


class IncidentCreate(BaseModel):
    equipement_id: int
    titre: str = Field(min_length=3, max_length=150)
    description: str | None = None
    gravite: GraviteIncident


class IncidentUpdate(BaseModel):
    statut: StatutIncident


class IncidentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    equipement_id: int
    titre: str
    description: str | None
    gravite: GraviteIncident
    statut: StatutIncident
    cree_le: datetime