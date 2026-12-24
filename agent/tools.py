
import requests
from datetime import date, timedelta

API_URL = "http://127.0.0.1:8000"


def get_available_slots(date_debut, date_fin):
    """Récupérer les créneaux réellement disponibles."""

    try:
        response = requests.get(
            f"{API_URL}/appointments/disponibilites",
            params={
                "date_debut": date_debut,
                "date_fin": date_fin
            },
            timeout=10
        )

        response.raise_for_status()
        return response.json()

    except requests.RequestException as e:
        return {"error": f"Erreur API : {str(e)}"}


def find_patient_by_phone(telephone):
    """Rechercher un patient par son numéro de téléphone."""

    try:
        response = requests.get(
            f"{API_URL}/patients/telephone/{telephone}",
            timeout=10
        )

        if response.status_code == 404:
            return None

        response.raise_for_status()
        return response.json()

    except requests.RequestException as e:
        return {"error": f"Erreur API : {str(e)}"}


def create_appointment(
    patient_id,
    date_rendez_vous,
    heure_rendez_vous,
    note_id=None
):
    """Créer un rendez-vous après confirmation de la secrétaire."""

    try:
        response = requests.post(
            f"{API_URL}/appointments",
            json={
                "patient_id": patient_id,
                "date_rendez_vous": date_rendez_vous,
                "heure_rendez_vous": heure_rendez_vous,
                "note_id": note_id
            },
            timeout=10
        )

        response.raise_for_status()
        return response.json()

    except requests.RequestException as e:
        return {"error": f"Erreur API : {str(e)}"}


def get_tomorrow_appointments():
    """Récupérer les rendez-vous de demain."""

    try:
        response = requests.get(
            f"{API_URL}/rappels/demain",
            timeout=10
        )

        response.raise_for_status()
        return response.json()

    except requests.RequestException as e:
        return {"error": f"Erreur API : {str(e)}"}



def update_reminder_status(appointment_id, statut, erreur=None):
    """Enregistrer le statut d'un rappel."""

    try:
        response = requests.post(
            f"{API_URL}/rappels/{appointment_id}",
            json={
                "statut": statut,
                "erreur": erreur
            },
            timeout=10
        )

        if response.status_code != 200:
            print("STATUT ENVOYE:", repr(statut))
            print("REPONSE API:", response.status_code)
            print("DETAIL API:", response.text)

        response.raise_for_status()
        return response.json()

    except requests.RequestException as e:
        print("ERREUR UPDATE RAPPEL:", e)
        return {"error": f"Erreur API : {str(e)}"}



def get_controles_a_planifier():
    """Récupérer les contrôles médicaux sans rendez-vous."""

    try:
        response = requests.get(
            f"{API_URL}/controles-a-planifier",
            timeout=10
        )

        response.raise_for_status()
        return response.json()

    except requests.RequestException as e:
        return {"error": f"Erreur API : {str(e)}"}


def create_chat_appointment(payload):
    """Créer le patient éventuel et le rendez-vous après confirmation UI."""
    try:
        response = requests.post(
            f"{API_URL}/appointments/chat-confirm",
            json=payload,
            timeout=15
        )
        response.raise_for_status()
        return response.json()
    except requests.HTTPError as exc:
        try:
            detail = exc.response.json().get("detail", str(exc))
        except (ValueError, AttributeError):
            detail = str(exc)
        return {"error": detail, "status_code": getattr(exc.response, "status_code", None)}
    except requests.RequestException as exc:
        return {"error": f"Erreur API : {exc}"}
