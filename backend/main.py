
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import Optional
from datetime import date, datetime, time, timedelta
import calendar
import re
import hashlib
import secrets

from backend.database import get_connection, init_db, hash_password
from backend.appointment_chat import router as appointment_chat_router


app = FastAPI(
    title="MediAssist API",
    description="API de gestion des dossiers medicaux",
    version="1.0.0"
)

app.include_router(appointment_chat_router)


# =====================================
# MODELES
# =====================================

class PatientCreate(BaseModel):
    nom: str
    prenom: str
    date_naissance: Optional[str] = None
    telephone: Optional[str] = None
    email: Optional[str] = None
    adresse: Optional[str] = None


class AppointmentCreate(BaseModel):
    patient_id: int
    date_rendez_vous: str
    heure_rendez_vous: str
    note_id: Optional[int] = None


class RappelUpdate(BaseModel):
    statut: str
    erreur: Optional[str] = None


class LoginRequest(BaseModel):
    username: str
    password: str


class SessionRequest(BaseModel):
    token: str


class NoteConsultationCreate(BaseModel):
    patient_id: int
    date_consultation: str
    observations: str
    delai_controle: Optional[str] = None


# =====================================
# INITIALISATION
# =====================================

@app.on_event("startup")
def startup():
    init_db()
    print("Base de donnees initialisee avec succes !")


# =====================================
# ACCUEIL ET HEALTH
# =====================================

@app.get("/")
def accueil():
    return {"message": "Bienvenue dans MediAssist API"}


@app.get("/health")
def health():
    return {
        "status": "OK",
        "application": "MediAssist"
    }


# =====================================
# AUTHENTIFICATION ET SESSIONS
# =====================================

@app.post("/login")
def login(user: LoginRequest):

    connection = get_connection()

    utilisateur = connection.execute("""
        SELECT * FROM users
        WHERE username = ?
        AND password_hash = ?
    """, (
        user.username,
        hash_password(user.password)
    )).fetchone()

    if utilisateur is None:
        connection.close()
        raise HTTPException(
            status_code=401,
            detail="Identifiant ou mot de passe incorrect"
        )

    token = secrets.token_urlsafe(32)

    token_hash = hashlib.sha256(
        token.encode()
    ).hexdigest()

    expiration = (
        datetime.now() + timedelta(days=7)
    ).isoformat()

    connection.execute("""
        INSERT INTO user_sessions (
            user_id,
            token_hash,
            expires_at
        )
        VALUES (?, ?, ?)
    """, (
        utilisateur["id"],
        token_hash,
        expiration
    ))

    connection.commit()
    connection.close()

    return {
        "message": "Connexion reussie",
        "username": utilisateur["username"],
        "role": utilisateur["role"],
        "session_token": token
    }


@app.post("/session")
def verifier_session(session: SessionRequest):

    token_hash = hashlib.sha256(
        session.token.encode()
    ).hexdigest()

    connection = get_connection()

    resultat = connection.execute("""
        SELECT
            users.username,
            users.role,
            user_sessions.id AS session_id,
            user_sessions.expires_at
        FROM user_sessions
        JOIN users ON users.id = user_sessions.user_id
        WHERE user_sessions.token_hash = ?
    """, (token_hash,)).fetchone()

    if resultat is None:
        connection.close()
        raise HTTPException(
            status_code=401,
            detail="Session invalide"
        )

    if datetime.fromisoformat(resultat["expires_at"]) <= datetime.now():

        connection.execute(
            "DELETE FROM user_sessions WHERE id = ?",
            (resultat["session_id"],)
        )

        connection.commit()
        connection.close()

        raise HTTPException(
            status_code=401,
            detail="Session expiree"
        )

    utilisateur = {
        "username": resultat["username"],
        "role": resultat["role"]
    }

    connection.close()

    return utilisateur


@app.post("/logout")
def logout(session: SessionRequest):

    token_hash = hashlib.sha256(
        session.token.encode()
    ).hexdigest()

    connection = get_connection()

    connection.execute("""
        DELETE FROM user_sessions
        WHERE token_hash = ?
    """, (token_hash,))

    connection.commit()
    connection.close()

    return {"message": "Deconnexion reussie"}


# =====================================
# GESTION DES PATIENTS
# =====================================

@app.post("/patients")
def ajouter_patient(patient: PatientCreate):

    connection = get_connection()

    cursor = connection.execute("""
        INSERT INTO patients
        (nom, prenom, date_naissance, telephone, email, adresse)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (
        patient.nom,
        patient.prenom,
        patient.date_naissance,
        patient.telephone,
        patient.email,
        patient.adresse
    ))

    patient_id = cursor.lastrowid
    connection.commit()

    nouveau_patient = connection.execute(
        "SELECT * FROM patients WHERE id = ?",
        (patient_id,)
    ).fetchone()

    connection.close()

    return dict(nouveau_patient)


@app.get("/patients")
def afficher_patients():

    connection = get_connection()

    patients = connection.execute("""
        SELECT * FROM patients
        ORDER BY id DESC
    """).fetchall()

    connection.close()

    return [dict(patient) for patient in patients]


@app.get("/patients/{patient_id}")
def consulter_patient(patient_id: int):

    connection = get_connection()

    patient = connection.execute(
        "SELECT * FROM patients WHERE id = ?",
        (patient_id,)
    ).fetchone()

    connection.close()

    if patient is None:
        raise HTTPException(
            status_code=404,
            detail="Patient introuvable"
        )

    return dict(patient)


@app.put("/patients/{patient_id}")
def modifier_patient(patient_id: int, patient: PatientCreate):

    connection = get_connection()

    resultat = connection.execute(
        "SELECT id FROM patients WHERE id = ?",
        (patient_id,)
    ).fetchone()

    if resultat is None:
        connection.close()
        raise HTTPException(
            status_code=404,
            detail="Patient introuvable"
        )

    connection.execute("""
        UPDATE patients
        SET nom = ?,
            prenom = ?,
            date_naissance = ?,
            telephone = ?,
            email = ?,
            adresse = ?
        WHERE id = ?
    """, (
        patient.nom,
        patient.prenom,
        patient.date_naissance,
        patient.telephone,
        patient.email,
        patient.adresse,
        patient_id
    ))

    connection.commit()

    patient_modifie = connection.execute(
        "SELECT * FROM patients WHERE id = ?",
        (patient_id,)
    ).fetchone()

    connection.close()

    return dict(patient_modifie)


@app.delete("/patients/{patient_id}")
def supprimer_patient(patient_id: int):

    connection = get_connection()

    resultat = connection.execute(
        "SELECT id FROM patients WHERE id = ?",
        (patient_id,)
    ).fetchone()

    if resultat is None:
        connection.close()
        raise HTTPException(
            status_code=404,
            detail="Patient introuvable"
        )

    connection.execute(
        "DELETE FROM patients WHERE id = ?",
        (patient_id,)
    )

    connection.commit()
    connection.close()

    return {"message": "Patient supprime avec succes"}


# =====================================
# RECHERCHE PATIENT PAR TELEPHONE
# =====================================

@app.get("/patients/telephone/{telephone}")
def rechercher_patient_telephone(telephone: str):

    connection = get_connection()

    patient = connection.execute(
        "SELECT * FROM patients WHERE telephone = ?",
        (telephone,)
    ).fetchone()

    connection.close()

    if patient is None:
        raise HTTPException(
            status_code=404,
            detail="Patient introuvable"
        )

    return dict(patient)


# =====================================
# GESTION DES RENDEZ-VOUS
# =====================================

def verifier_creneau(date_rdv: date, heure_rdv: time):

    if date_rdv < date.today():
        raise HTTPException(
            status_code=400,
            detail="Impossible de reserver une date passee"
        )

    if date_rdv.weekday() == 6:
        raise HTTPException(
            status_code=400,
            detail="Le cabinet est ferme le dimanche"
        )

    debut = time(8, 0)
    fin = time(17, 0)
    pause_debut = time(12, 0)
    pause_fin = time(13, 0)

    fin_rdv = (
        datetime.combine(date_rdv, heure_rdv)
        + timedelta(minutes=30)
    ).time()

    if heure_rdv < debut or fin_rdv > fin:
        raise HTTPException(
            status_code=400,
            detail="Horaire en dehors des heures de travail"
        )

    if heure_rdv < pause_fin and fin_rdv > pause_debut:
        raise HTTPException(
            status_code=400,
            detail="Le cabinet est en pause dejeuner"
        )

    if heure_rdv.minute not in (0, 30) or heure_rdv.second != 0:
        raise HTTPException(
            status_code=400,
            detail="Les rendez-vous commencent a HH:00 ou HH:30"
        )


# =====================================
# DISPONIBILITES
# =====================================

@app.get("/appointments/disponibilites")
def disponibilites(date_debut: str, date_fin: str):

    try:
        debut = date.fromisoformat(date_debut)
        fin = date.fromisoformat(date_fin)
    except ValueError:
        raise HTTPException(
            status_code=400,
            detail="Format de date invalide (AAAA-MM-JJ)"
        )

    if fin < debut:
        raise HTTPException(
            status_code=400,
            detail="La date de fin doit etre apres la date de debut"
        )

    if (fin - debut).days > 120:
        raise HTTPException(
            status_code=400,
            detail="La periode demandee ne doit pas depasser 120 jours"
        )

    connection = get_connection()

    rendez_vous = connection.execute("""
        SELECT date_rendez_vous, heure_rendez_vous
        FROM appointments
        WHERE statut != 'Annule'
          AND date_rendez_vous BETWEEN ? AND ?
    """, (
        date_debut,
        date_fin
    )).fetchall()

    connection.close()

    occupes = {
        (rdv["date_rendez_vous"], rdv["heure_rendez_vous"])
        for rdv in rendez_vous
    }

    disponibilites = []
    jour = debut

    while jour <= fin:

        if jour.weekday() != 6 and jour >= date.today():

            heure = datetime.combine(jour, time(8, 0))

            while heure.time() < time(17, 0):

                heure_fin = heure + timedelta(minutes=30)

                if (
                    heure.time() < time(12, 0)
                    or heure.time() >= time(13, 0)
                ):

                    creneau = (
                        jour.isoformat(),
                        heure.strftime("%H:%M")
                    )

                    if (
                        creneau not in occupes
                        and heure_fin.time() <= time(17, 0)
                    ):

                        if (
                            jour > date.today()
                            or heure.time() > datetime.now().time()
                        ):
                            disponibilites.append({
                                "date": jour.isoformat(),
                                "heure": heure.strftime("%H:%M")
                            })

                heure += timedelta(minutes=30)

        jour += timedelta(days=1)

    return disponibilites


# =====================================
# AJOUTER UN RENDEZ-VOUS
# =====================================

@app.post("/appointments")
def ajouter_rendez_vous(appointment: AppointmentCreate):

    try:
        date_rdv = date.fromisoformat(
            appointment.date_rendez_vous
        )

        heure_rdv = time.fromisoformat(
            appointment.heure_rendez_vous
        )

    except ValueError:
        raise HTTPException(
            status_code=400,
            detail="Format de date ou heure invalide"
        )

    verifier_creneau(date_rdv, heure_rdv)

    connection = get_connection()

    patient = connection.execute(
        "SELECT id FROM patients WHERE id = ?",
        (appointment.patient_id,)
    ).fetchone()

    if patient is None:
        connection.close()
        raise HTTPException(
            status_code=404,
            detail="Patient introuvable"
        )

    if appointment.note_id is not None:

        note = connection.execute("""
            SELECT id
            FROM notes_consultation
            WHERE id = ?
              AND patient_id = ?
        """, (
            appointment.note_id,
            appointment.patient_id
        )).fetchone()

        if note is None:
            connection.close()
            raise HTTPException(
                status_code=404,
                detail="Note de consultation introuvable pour ce patient"
            )

        controle_existant = connection.execute("""
            SELECT id
            FROM appointments
            WHERE note_id = ?
              AND statut != 'Annule'
        """, (
            appointment.note_id,
        )).fetchone()

        if controle_existant:
            connection.close()
            raise HTTPException(
                status_code=409,
                detail="Un rendez-vous est deja planifie pour cette consultation"
            )

    existant = connection.execute("""
        SELECT id
        FROM appointments
        WHERE date_rendez_vous = ?
          AND heure_rendez_vous = ?
          AND statut != 'Annule'
    """, (
        appointment.date_rendez_vous,
        heure_rdv.strftime("%H:%M")
    )).fetchone()

    if existant:
        connection.close()
        raise HTTPException(
            status_code=409,
            detail="Ce creneau vient d'etre reserve. Choisissez un autre horaire."
        )

    cursor = connection.execute("""
        INSERT INTO appointments (
            patient_id,
            date_rendez_vous,
            heure_rendez_vous,
            statut,
            note_id
        )
        VALUES (?, ?, ?, 'Confirme', ?)
    """, (
        appointment.patient_id,
        appointment.date_rendez_vous,
        heure_rdv.strftime("%H:%M"),
        appointment.note_id
    ))

    appointment_id = cursor.lastrowid
    connection.commit()

    nouveau_rdv = connection.execute(
        "SELECT * FROM appointments WHERE id = ?",
        (appointment_id,)
    ).fetchone()

    connection.close()

    return dict(nouveau_rdv)


# =====================================
# CONTROLES MEDICAUX A PLANIFIER
# =====================================

@app.get("/controles-a-planifier")
def afficher_controles_a_planifier():

    connection = get_connection()

    controles = connection.execute("""
        SELECT
            notes_consultation.id AS note_id,
            notes_consultation.patient_id,
            patients.nom,
            patients.prenom,
            patients.telephone,
            notes_consultation.date_consultation,
            notes_consultation.delai_controle,
            notes_consultation.date_controle_prevue,
            notes_consultation.observations
        FROM notes_consultation
        JOIN patients
            ON notes_consultation.patient_id = patients.id
        LEFT JOIN appointments
            ON appointments.note_id = notes_consultation.id
            AND appointments.statut != 'Annule'
        WHERE notes_consultation.date_controle_prevue IS NOT NULL
          AND appointments.id IS NULL
        ORDER BY notes_consultation.date_controle_prevue ASC
    """).fetchall()

    connection.close()

    return [dict(controle) for controle in controles]


# =====================================
# LISTE DES RENDEZ-VOUS
# =====================================

@app.get("/appointments")
def afficher_rendez_vous():

    connection = get_connection()

    rendez_vous = connection.execute("""
        SELECT
            appointments.id,
            appointments.patient_id,
            patients.nom,
            patients.prenom,
            patients.telephone,
            patients.email,
            appointments.date_rendez_vous,
            appointments.heure_rendez_vous,
            appointments.statut
        FROM appointments
        JOIN patients
            ON appointments.patient_id = patients.id
        WHERE appointments.statut != 'Annule'
        ORDER BY
            appointments.date_rendez_vous ASC,
            appointments.heure_rendez_vous ASC
    """).fetchall()

    connection.close()

    return [dict(rdv) for rdv in rendez_vous]


# =====================================
# NOTES DE CONSULTATION
# =====================================

def calculer_date_controle(date_consultation, delai_controle):

    if not delai_controle:
        return None

    texte = delai_controle.strip().lower()

    resultat = re.search(
        r"(\d+)\s*(mois|ans?|annees?)",
        texte
    )

    if not resultat:
        return None

    nombre = int(resultat.group(1))
    unite = resultat.group(2)

    date_depart = date.fromisoformat(date_consultation)

    if unite == "mois":

        mois_total = date_depart.month + nombre

        nouvelle_annee = (
            date_depart.year + (mois_total - 1) // 12
        )

        nouveau_mois = (mois_total - 1) % 12 + 1

        dernier_jour = calendar.monthrange(
            nouvelle_annee,
            nouveau_mois
        )[1]

        nouveau_jour = min(
            date_depart.day,
            dernier_jour
        )

        date_controle = date(
            nouvelle_annee,
            nouveau_mois,
            nouveau_jour
        )

    else:

        nouvelle_annee = date_depart.year + nombre

        date_controle = date(
            nouvelle_annee,
            date_depart.month,
            min(
                date_depart.day,
                calendar.monthrange(
                    nouvelle_annee,
                    date_depart.month
                )[1]
            )
        )

    return date_controle.isoformat()


@app.get("/notes-consultation/{patient_id}")
def afficher_notes_consultation(patient_id: int):

    connection = get_connection()

    patient = connection.execute(
        "SELECT id FROM patients WHERE id = ?",
        (patient_id,)
    ).fetchone()

    if patient is None:
        connection.close()
        raise HTTPException(
            status_code=404,
            detail="Patient introuvable"
        )

    notes = connection.execute("""
        SELECT *
        FROM notes_consultation
        WHERE patient_id = ?
        ORDER BY date_consultation DESC, id DESC
    """, (
        patient_id,
    )).fetchall()

    connection.close()

    return [dict(note) for note in notes]


@app.post("/notes-consultation")
def ajouter_note_consultation(note: NoteConsultationCreate):

    if not note.observations.strip():
        raise HTTPException(
            status_code=400,
            detail="Les observations sont obligatoires"
        )

    try:
        date.fromisoformat(note.date_consultation)

    except ValueError:
        raise HTTPException(
            status_code=400,
            detail="Format de date invalide (AAAA-MM-JJ)"
        )

    date_controle = calculer_date_controle(
        note.date_consultation,
        note.delai_controle
    )

    connection = get_connection()

    patient = connection.execute(
        "SELECT id FROM patients WHERE id = ?",
        (note.patient_id,)
    ).fetchone()

    if patient is None:
        connection.close()
        raise HTTPException(
            status_code=404,
            detail="Patient introuvable"
        )

    cursor = connection.execute("""
        INSERT INTO notes_consultation (
            patient_id,
            date_consultation,
            observations,
            delai_controle,
            date_controle_prevue
        )
        VALUES (?, ?, ?, ?, ?)
    """, (
        note.patient_id,
        note.date_consultation,
        note.observations.strip(),
        note.delai_controle,
        date_controle
    ))

    note_id = cursor.lastrowid
    connection.commit()

    nouvelle_note = connection.execute("""
        SELECT
            notes_consultation.*,
            patients.nom,
            patients.prenom
        FROM notes_consultation
        JOIN patients
            ON notes_consultation.patient_id = patients.id
        WHERE notes_consultation.id = ?
    """, (
        note_id,
    )).fetchone()

    connection.close()

    return dict(nouvelle_note)


# =====================================
# GESTION DES RAPPELS
# =====================================

@app.get("/rappels/demain")
def afficher_rappels_demain():

    demain = (
        date.today() + timedelta(days=1)
    ).isoformat()

    connection = get_connection()

    rappels = connection.execute("""
        SELECT
            appointments.id AS appointment_id,
            appointments.patient_id,
            patients.nom,
            patients.prenom,
            patients.telephone,
            patients.email,
            appointments.date_rendez_vous,
            appointments.heure_rendez_vous,
            appointments.statut AS statut_rendez_vous,
            rappels.id AS rappel_id,
            rappels.statut AS statut_rappel,
            rappels.date_envoi,
            rappels.erreur
        FROM appointments
        JOIN patients
            ON appointments.patient_id = patients.id
        LEFT JOIN rappels
            ON appointments.id = rappels.appointment_id
        WHERE appointments.date_rendez_vous = ?
          AND appointments.statut != 'Annule'
        ORDER BY appointments.heure_rendez_vous ASC
    """, (
        demain,
    )).fetchall()

    connection.close()

    return [dict(rdv) for rdv in rappels]


@app.post("/rappels/{appointment_id}")
def enregistrer_rappel(
    appointment_id: int,
    rappel: RappelUpdate
):

    statuts_autorises = [
        "En attente",
        "Envoye",
        "Erreur",
        "Sans email"
    ]

    if rappel.statut not in statuts_autorises:
        raise HTTPException(
            status_code=400,
            detail="Statut de rappel invalide"
        )

    connection = get_connection()

    appointment = connection.execute("""
        SELECT id, statut
        FROM appointments
        WHERE id = ?
    """, (
        appointment_id,
    )).fetchone()

    if appointment is None or appointment["statut"] == "Annule":
        connection.close()
        raise HTTPException(
            status_code=404,
            detail="Rendez-vous introuvable ou annule"
        )

    ancien_rappel = connection.execute("""
        SELECT *
        FROM rappels
        WHERE appointment_id = ?
    """, (
        appointment_id,
    )).fetchone()

    if ancien_rappel and ancien_rappel["statut"] == "Envoye":
        connection.close()
        return {
            "message": "Ce rappel a deja ete envoye.",
            "rappel": dict(ancien_rappel)
        }

    connection.execute("""
        INSERT INTO rappels (
            appointment_id,
            statut,
            date_envoi,
            erreur
        )
        VALUES (
            ?,
            ?,
            CASE WHEN ? = 'Envoye' THEN CURRENT_TIMESTAMP ELSE NULL END,
            ?
        )
        ON CONFLICT(appointment_id)
        DO UPDATE SET
            statut = excluded.statut,
            date_envoi = CASE
                WHEN excluded.statut = 'Envoye'
                THEN CURRENT_TIMESTAMP
                ELSE rappels.date_envoi
            END,
            erreur = excluded.erreur
    """, (
        appointment_id,
        rappel.statut,
        rappel.statut,
        rappel.erreur
    ))

    connection.commit()

    resultat = connection.execute("""
        SELECT *
        FROM rappels
        WHERE appointment_id = ?
    """, (
        appointment_id,
    )).fetchone()

    connection.close()

    return {
        "message": "Statut du rappel enregistre avec succes.",
        "rappel": dict(resultat)
    }


# =====================================
# SUPPRIMER UN RENDEZ-VOUS
# =====================================

@app.delete("/appointments/{appointment_id}")
def supprimer_rendez_vous(appointment_id: int):

    connection = get_connection()

    rendez_vous = connection.execute(
        "SELECT id FROM appointments WHERE id = ?",
        (appointment_id,)
    ).fetchone()

    if rendez_vous is None:
        connection.close()
        raise HTTPException(
            status_code=404,
            detail="Rendez-vous introuvable"
        )

    connection.execute(
        "DELETE FROM appointments WHERE id = ?",
        (appointment_id,)
    )

    connection.commit()
    connection.close()

    return {"message": "Rendez-vous supprime avec succes"}
