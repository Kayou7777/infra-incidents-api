import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app

TEST_API_KEY = "cle-de-test-pytest"
HEADERS = {"X-API-Key": TEST_API_KEY}

# Base SQLite en mémoire dédiée aux tests (isolée de netwatch.db)
test_engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)


@event.listens_for(test_engine, "connect")
def _set_sqlite_pragma(dbapi_connection, connection_record):
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture
def client(monkeypatch):
    # Simule la variable API_KEY (utile plus tard sur GitHub Actions où .env n'existe pas)
    monkeypatch.setenv("API_KEY", TEST_API_KEY)
    Base.metadata.create_all(bind=test_engine)
    app.dependency_overrides[get_db] = override_get_db
    yield TestClient(app)
    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=test_engine)


def test_health(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_acces_sans_cle_ou_mauvaise_cle(client):
    assert client.get("/equipements").status_code == 401
    assert client.get("/equipements", headers={"X-API-Key": "fausse"}).status_code == 401


def test_equipement_creation_doublon_et_ip_invalide(client):
    payload = {
        "nom": "Borne-Accueil-01",
        "type_equipement": "wifi",
        "client": "Hotel-Central",
        "adresse_ip": "192.168.10.20",
    }
    resp = client.post("/equipements", json=payload, headers=HEADERS)
    assert resp.status_code == 201
    assert resp.json()["statut"] == "en_ligne"

    # Doublon d'IP -> 409
    assert client.post("/equipements", json=payload, headers=HEADERS).status_code == 409

    # IP invalide -> 422
    bad_payload = {**payload, "adresse_ip": "999.1.1.1"}
    assert client.post("/equipements", json=bad_payload, headers=HEADERS).status_code == 422


def test_cycle_incidents_critiques_multiples(client):
    eq = client.post(
        "/equipements",
        json={
            "nom": "Switch-Coeur-01",
            "type_equipement": "switch",
            "client": "Mairie",
            "adresse_ip": "10.0.0.1",
        },
        headers=HEADERS,
    ).json()

    # Deux incidents critiques ouverts sur le même équipement
    inc1 = client.post(
        "/incidents",
        json={"equipement_id": eq["id"], "titre": "Port 1 down", "gravite": "critique"},
        headers=HEADERS,
    ).json()
    inc2 = client.post(
        "/incidents",
        json={"equipement_id": eq["id"], "titre": "Port 2 down", "gravite": "critique"},
        headers=HEADERS,
    ).json()

    assert client.get("/equipements", headers=HEADERS).json()[0]["statut"] == "degrade"

    # On résout le premier : il en reste un ouvert -> doit RESTER en "degrade"
    client.patch(f"/incidents/{inc1['id']}", json={"statut": "resolu"}, headers=HEADERS)
    assert client.get("/equipements", headers=HEADERS).json()[0]["statut"] == "degrade"

    # On résout le dernier -> doit repasser en "en_ligne"
    client.patch(f"/incidents/{inc2['id']}", json={"statut": "resolu"}, headers=HEADERS)
    assert client.get("/equipements", headers=HEADERS).json()[0]["statut"] == "en_ligne"


def test_incident_equipement_inexistant(client):
    resp = client.post(
        "/incidents",
        json={"equipement_id": 999, "titre": "Fantôme", "gravite": "basse"},
        headers=HEADERS,
    )
    assert resp.status_code == 404