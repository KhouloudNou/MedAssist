
import requests

API_URL = "http://127.0.0.1:8000"


# =========================
# AUTHENTIFICATION
# =========================

def login_user(username, password):

    try:
        response = requests.post(
            f"{API_URL}/login",
            json={
                "username": username,
                "password": password
            }
        )

        response.raise_for_status()
        return response.json()

    except requests.RequestException:
        return None

def verify_session(token):

    try:
        response = requests.post(
            f"{API_URL}/session",
            json={"token": token},
            timeout=10
        )

        response.raise_for_status()
        return response.json()

    except requests.RequestException:
        return None


def logout_user(token):

    try:
        response = requests.post(
            f"{API_URL}/logout",
            json={"token": token},
            timeout=10
        )

        response.raise_for_status()
        return True

    except requests.RequestException:
        return False

# =========================
# GESTION DES PATIENTS
# =========================

def get_patients():

    try:
        response = requests.get(f"{API_URL}/patients")
        response.raise_for_status()
        return response.json()

    except requests.RequestException:
        return None


def get_patient(patient_id):

    try:
        response = requests.get(f"{API_URL}/patients/{patient_id}")
        response.raise_for_status()
        return response.json()

    except requests.RequestException:
        return None


def add_patient(patient_data):

    try:
        response = requests.post(
            f"{API_URL}/patients",
            json=patient_data
        )
        response.raise_for_status()
        return response.json()

    except requests.RequestException:
        return None


def update_patient(patient_id, patient_data):

    try:
        response = requests.put(
            f"{API_URL}/patients/{patient_id}",
            json=patient_data
        )
        response.raise_for_status()
        return response.json()

    except requests.RequestException:
        return None


def delete_patient(patient_id):

    try:
        response = requests.delete(
            f"{API_URL}/patients/{patient_id}"
        )
        response.raise_for_status()
        return True

    except requests.RequestException:
        return False


# =========================
# GESTION DES RENDEZ-VOUS
# =========================

def get_rendez_vous():

    try:
        response = requests.get(f"{API_URL}/appointments")
        response.raise_for_status()
        return response.json()

    except requests.RequestException:
        return None


def delete_rendez_vous(appointment_id):

    try:
        response = requests.delete(
            f"{API_URL}/appointments/{appointment_id}"
        )
        response.raise_for_status()
        return True

    except requests.RequestException:
        return False


# =========================
# NOTES DE CONSULTATION
# =========================

def add_note_consultation(note_data):

    try:
        response = requests.post(
            f"{API_URL}/notes-consultation",
            json=note_data
        )

        response.raise_for_status()
        return response.json()

    except requests.RequestException:
        return None


def get_notes_consultation(patient_id):

    try:
        response = requests.get(
            f"{API_URL}/notes-consultation/{patient_id}"
        )

        response.raise_for_status()
        return response.json()

    except requests.RequestException:
        return None


def get_controles_a_planifier():
    try:
        response = requests.get(
            f"{API_URL}/controles-a-planifier",
            timeout=10
        )
        response.raise_for_status()
        return response.json()

    except requests.RequestException as e:
        return {"error": f"Erreur API : {str(e)}"}

    
