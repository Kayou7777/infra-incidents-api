# Infra Incidents API

[![CI](https://github.com/Kayou7777/infra-incidents-api/actions/workflows/ci.yml/badge.svg)](https://github.com/Kayou7777/infra-incidents-api/actions/workflows/ci.yml)

API REST de supervision de parc réseau et de gestion d'incidents clients, construite avec **FastAPI**, **PostgreSQL 18**, **Docker Compose** et une pipeline **CI/CD GitHub Actions** avec scan de vulnérabilités **Trivy**.

## Fonctionnalités

- Inventaire d'équipements réseau (`wifi`, `voip`, `switch`, `serveur`) avec validation d'adresse IPv4/IPv6 (`IPvAnyAddress`) et prévention des doublons (`409 Conflict`).
- Suivi d'incidents (`basse`, `moyenne`, `critique`) reliés aux équipements par clé étrangère (`ON DELETE CASCADE`).
- Recalcul automatique du statut d'un équipement : il passe en `degrade` dès qu'au moins un incident `critique` est actif et revient à `en_ligne` une fois tous résolus.
- Authentification par clé API (`X-API-Key`) avec comparaison en temps constant (`secrets.compare_digest`).
- Script de supervision (`monitor/healthcheck.py`) qui teste les équipements en TCP, ouvre un incident critique sans doublon en cas de panne et le résout automatiquement au retour du service.

## Stack technique

- **API & validation** : Python 3.14, FastAPI, Pydantic v2
- **Base de données** : SQLAlchemy 2, Psycopg 3, PostgreSQL 18 (SQLite en dev local/tests)
- **Conteneurisation** : Docker (image *multi-stage* `python:3.14-slim`, utilisateur non-root), Docker Compose
- **Qualité & CI/CD** : Pytest, Ruff, GitHub Actions, Trivy

## Architecture du projet

```text
app/
  database.py       # Connexion SQLAlchemy et gestion de session (get_db)
  models.py         # Tables SQL (equipements, incidents)
  schemas.py        # Contrats d'entrée/sortie Pydantic v2
  main.py           # Routes HTTP, auth par clé API et logique métier
monitor/
  healthcheck.py    # Sonde TCP idempotente connectée à l'API
tests/
  test_api.py       # Tests automatisés sur base SQLite en mémoire
Dockerfile          # Image multi-stage exécutée par appuser (UID 10001)
docker-compose.yml  # Stack API + PostgreSQL 18 + sonde monitor (toutes les 60 s)
.github/workflows/ci.yml  # Lint Ruff, pytest, build Docker et scan Trivy
```

## Démarrage rapide (Docker Compose)

1. Cloner le dépôt et préparer les variables d'environnement :
   ```bash
   cp .env.example .env
   ```
2. Générer des valeurs locales sécurisées pour `API_KEY` et `POSTGRES_PASSWORD` dans `.env` :
   ```bash
   python -c "import secrets; print(secrets.token_urlsafe(32))"
   python -c "import secrets; print(secrets.token_hex(16))"
   ```
3. Lancer l'API et PostgreSQL :
   ```bash
   docker compose up --build
   ```
4. Ouvrir la documentation interactive Swagger UI sur `http://127.0.0.1:8000/docs`, cliquer sur **Authorize** et renseigner la valeur de `API_KEY`.

## Routes principales

| Méthode | Route | Auth | Rôle |
| :--- | :--- | :---: | :--- |
| `GET` | `/health` | Non | Vérifie que l'API répond (`{"status": "ok"}`) |
| `POST` | `/equipements` | Oui | Ajoute un équipement (`201`, `409` si IP existante, `422` si invalide) |
| `GET` | `/equipements` | Oui | Liste les équipements (filtre optionnel `?client=...`) |
| `POST` | `/incidents` | Oui | Ouvre un incident (`201`, `404` si équipement inconnu) |
| `GET` | `/incidents` | Oui | Liste les incidents (filtre optionnel `?statut=...`) |
| `PATCH` | `/incidents/{incident_id}` | Oui | Met à jour le statut (`ouvert`, `en_cours`, `resolu`) |

## Lancer la sonde et les tests

- **Tests automatisés** (sans base externe ni `.env`) :
  ```bash
  python -m pytest -v
  ```
- **Supervision réseau** (avec l'API active) :
  ```bash
  python monitor/healthcheck.py
  ```