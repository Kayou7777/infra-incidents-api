import os
import secrets
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Security, status
from fastapi.security import APIKeyHeader
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import Base, engine, get_db
from app.models import Equipement, Incident
from app.schemas import (
    EquipementCreate,
    EquipementRead,
    IncidentCreate,
    IncidentRead,
    IncidentUpdate,
    StatutIncident,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title="Infra Incidents API",
    description="Supervision de parc réseau et gestion d'incidents clients",
    version="0.1.0",
    lifespan=lifespan,
)

api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


def verifier_api_key(api_key: str | None = Security(api_key_header)) -> None:
    attendue = os.getenv("API_KEY")
    if not attendue:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="API_KEY non configurée côté serveur.",
        )
    if not api_key or not secrets.compare_digest(
        api_key.encode("utf-8"), attendue.encode("utf-8")
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Clé API manquante ou invalide.",
        )


def _recalculer_statut(equipement: Equipement, db: Session) -> None:
    critique_actif = db.scalar(
        select(Incident.id)
        .where(
            Incident.equipement_id == equipement.id,
            Incident.gravite == "critique",
            Incident.statut != "resolu",
        )
        .limit(1)
    )
    equipement.statut = "degrade" if critique_actif is not None else "en_ligne"


@app.get("/health", tags=["Système"])
def health():
    return {"status": "ok"}


@app.post(
    "/equipements",
    response_model=EquipementRead,
    status_code=status.HTTP_201_CREATED,
    tags=["Équipements"],
    dependencies=[Depends(verifier_api_key)],
)
def creer_equipement(payload: EquipementCreate, db: Annotated[Session, Depends(get_db)]):
    ip_str = str(payload.adresse_ip)
    existant = db.scalar(select(Equipement).where(Equipement.adresse_ip == ip_str))
    if existant:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Un équipement avec cette adresse IP existe déjà.",
        )
    eq = Equipement(
        nom=payload.nom,
        type_equipement=payload.type_equipement,
        client=payload.client,
        adresse_ip=ip_str,
    )
    db.add(eq)
    db.commit()
    db.refresh(eq)
    return eq


@app.get(
    "/equipements",
    response_model=list[EquipementRead],
    tags=["Équipements"],
    dependencies=[Depends(verifier_api_key)],
)
def lister_equipements( db: Annotated[Session, Depends(get_db)], client: str | None = None, ):
    stmt = select(Equipement)
    if client:
        stmt = stmt.where(Equipement.client == client)
    return db.scalars(stmt).all()


@app.post(
    "/incidents",
    response_model=IncidentRead,
    status_code=status.HTTP_201_CREATED,
    tags=["Incidents"],
    dependencies=[Depends(verifier_api_key)],
)
def ouvrir_incident(payload: IncidentCreate, db: Annotated[Session, Depends(get_db)]):
    eq = db.get(Equipement, payload.equipement_id)
    if not eq:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Équipement introuvable.",
        )
    incident = Incident(**payload.model_dump())
    db.add(incident)
    db.flush()
    _recalculer_statut(eq, db)
    db.commit()
    db.refresh(incident)
    return incident


@app.get(
    "/incidents",
    response_model=list[IncidentRead],
    tags=["Incidents"],
    dependencies=[Depends(verifier_api_key)],
)
def lister_incidents( db: Annotated[Session, Depends(get_db)], statut: StatutIncident | None = None,):
    stmt = select(Incident)
    if statut:
        stmt = stmt.where(Incident.statut == statut)
    return db.scalars(stmt).all()


@app.patch(
    "/incidents/{incident_id}",
    response_model=IncidentRead,
    tags=["Incidents"],
    dependencies=[Depends(verifier_api_key)],
)
def maj_statut_incident(
    incident_id: int, payload: IncidentUpdate, db: Annotated[Session, Depends(get_db)]
):
    incident = db.get(Incident, incident_id)
    if not incident:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Incident introuvable.",
        )
    incident.statut = payload.statut
    db.flush()
    eq = db.get(Equipement, incident.equipement_id)
    if eq:
        _recalculer_statut(eq, db)
    db.commit()
    db.refresh(incident)
    return incident