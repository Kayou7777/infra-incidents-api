import os
import socket
import sys

import httpx
from dotenv import load_dotenv

load_dotenv()

API_URL = os.getenv("API_URL", "http://127.0.0.1:8000")
API_KEY = os.getenv("API_KEY")
TIMEOUT = float(os.getenv("CHECK_TIMEOUT", "2.0"))
CHECK_PORT_OVERRIDE = os.getenv("CHECK_PORT")

TITRE_INCIDENT_AUTO = "[AUTO] Équipement injoignable"

PORTS_PAR_TYPE = {
    "wifi": 80,
    "voip": 5060,
    "switch": 22,
    "serveur": 443,
}


def port_cible(type_equipement: str) -> int:
    if CHECK_PORT_OVERRIDE:
        return int(CHECK_PORT_OVERRIDE)
    return PORTS_PAR_TYPE.get(type_equipement, 80)


def est_joignable(ip: str, port: int, timeout: float = TIMEOUT) -> bool:
    try:
        with socket.create_connection((ip, port), timeout=timeout):
            return True
    except OSError:
        return False


def main() -> int:
    if not API_KEY:
        print("Erreur : API_KEY manquante dans .env ou l'environnement.")
        return 1

    headers = {"X-API-Key": API_KEY}

    try:
        with httpx.Client(base_url=API_URL, headers=headers, timeout=5.0) as client:
            resp_eq = client.get("/equipements")
            resp_eq.raise_for_status()
            equipements = resp_eq.json()

            if not equipements:
                print("Aucun équipement enregistré dans l'API.")
                return 0

            resp_inc = client.get("/incidents")
            resp_inc.raise_for_status()
            incidents = resp_inc.json()

            # Regroupe les incidents auto encore actifs par equipement_id
            incidents_auto_actifs: dict[int, list[dict]] = {}
            for inc in incidents:
                if inc["titre"] == TITRE_INCIDENT_AUTO and inc["statut"] != "resolu":
                    incidents_auto_actifs.setdefault(inc["equipement_id"], []).append(inc)

            for eq in equipements:
                eq_id = eq["id"]
                nom = eq["nom"]
                ip = eq["adresse_ip"]
                port = port_cible(eq["type_equipement"])
                en_ligne = est_joignable(ip, port)
                ouverts = incidents_auto_actifs.get(eq_id, [])

                if en_ligne:
                    print(f"[OK] {nom} ({ip}:{port}) répond.")
                    for inc in ouverts:
                        r = client.patch(
                            f"/incidents/{inc['id']}",
                            json={"statut": "resolu"},
                        )
                        r.raise_for_status()
                        print(f"  -> Incident #{inc['id']} résolu automatiquement.")
                else:
                    print(f"[KO] {nom} ({ip}:{port}) injoignable.")
                    if ouverts:
                        print(
                            f"  -> Incident auto déjà actif (#{ouverts[0]['id']}), pas de doublon."
                        )
                    else:
                        payload = {
                            "equipement_id": eq_id,
                            "titre": TITRE_INCIDENT_AUTO,
                            "description": (
                                f"Échec de connexion TCP sur {ip}:{port} "
                                f"(timeout {TIMEOUT}s)."
                            ),
                            "gravite": "critique",
                        }
                        r = client.post("/incidents", json=payload)
                        r.raise_for_status()
                        nouvel_id = r.json()["id"]
                        print(f"  -> Incident critique #{nouvel_id} ouvert.")

    except httpx.HTTPError as exc:
        print(f"Erreur de communication avec l'API ({API_URL}) : {exc}")
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())