from datetime import date, datetime, time, timedelta
from typing import Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from backend.database import get_connection


router = APIRouter()


class ChatAppointmentCreate(BaseModel):
    patient_id: Optional[int] = None
    nom: Optional[str] = None
    prenom: Optional[str] = None
    telephone: Optional[str] = None
    email: Optional[str] = None
    date_rendez_vous: str
    heure_rendez_vous: str
    note_id: Optional[int] = None


def _validate_slot(date_text: str, time_text: str):
    try:
        appointment_date = date.fromisoformat(date_text)
        appointment_time = time.fromisoformat(time_text)
    except ValueError:
        raise HTTPException(status_code=400, detail="Date ou heure invalide.")

    if appointment_date < date.today():
        raise HTTPException(status_code=400, detail="La date demandée est passée.")
    if appointment_date.weekday() == 6:
        raise HTTPException(status_code=400, detail="Le cabinet est fermé le dimanche.")

    end_time = (
        datetime.combine(appointment_date, appointment_time)
        + timedelta(minutes=30)
    ).time()

    if appointment_time < time(8, 0) or end_time > time(17, 0):
        raise HTTPException(status_code=400, detail="Horaire hors des heures du cabinet.")
    if appointment_time < time(13, 0) and end_time > time(12, 0):
        raise HTTPException(status_code=400, detail="Le cabinet est en pause déjeuner.")
    if appointment_time.minute not in (0, 30) or appointment_time.second != 0:
        raise HTTPException(status_code=400, detail="Les rendez-vous commencent à HH:00 ou HH:30.")

    return appointment_date, appointment_time


@router.post("/appointments/chat-confirm")
def confirmer_rendez_vous_chat(appointment: ChatAppointmentCreate):
    """Créer le patient éventuel et le rendez-vous dans une seule transaction."""
    appointment_date, appointment_time = _validate_slot(
        appointment.date_rendez_vous,
        appointment.heure_rendez_vous
    )

    connection = get_connection()

    try:
        connection.execute("BEGIN IMMEDIATE")

        if appointment.patient_id is not None:
            patient = connection.execute(
                "SELECT id FROM patients WHERE id = ?",
                (appointment.patient_id,)
            ).fetchone()

            if patient is None:
                raise HTTPException(status_code=404, detail="Patient introuvable.")
            patient_id = patient["id"]

        else:
            nom = (appointment.nom or "").strip()
            prenom = (appointment.prenom or "").strip()
            telephone = (appointment.telephone or "").strip()

            if not nom or not prenom or not telephone:
                raise HTTPException(
                    status_code=400,
                    detail="Nom, prénom et téléphone sont obligatoires pour un nouveau patient."
                )

            patient_existant = connection.execute(
                "SELECT id FROM patients WHERE telephone = ?",
                (telephone,)
            ).fetchone()

            if patient_existant:
                patient_id = patient_existant["id"]
            else:
                cursor = connection.execute(
                    """
                    INSERT INTO patients (nom, prenom, telephone, email)
                    VALUES (?, ?, ?, ?)
                    """,
                    (nom, prenom, telephone, appointment.email)
                )
                patient_id = cursor.lastrowid

        if appointment.note_id is not None:
            note = connection.execute(
                """
                SELECT id FROM notes_consultation
                WHERE id = ? AND patient_id = ?
                """,
                (appointment.note_id, patient_id)
            ).fetchone()

            if note is None:
                raise HTTPException(
                    status_code=404,
                    detail="Note de consultation introuvable pour ce patient."
                )

            existing_control = connection.execute(
                """
                SELECT id FROM appointments
                WHERE note_id = ? AND statut != 'Annule'
                """,
                (appointment.note_id,)
            ).fetchone()

            if existing_control:
                raise HTTPException(
                    status_code=409,
                    detail="Un rendez-vous est déjà planifié pour cette consultation."
                )

        occupied = connection.execute(
            """
            SELECT id FROM appointments
            WHERE date_rendez_vous = ?
              AND heure_rendez_vous = ?
              AND statut != 'Annule'
            """,
            (appointment_date.isoformat(), appointment_time.strftime("%H:%M"))
        ).fetchone()

        if occupied:
            raise HTTPException(
                status_code=409,
                detail="Ce créneau vient d'être réservé. Choisissez une autre disponibilité."
            )

        cursor = connection.execute(
            """
            INSERT INTO appointments (
                patient_id, date_rendez_vous, heure_rendez_vous, statut, note_id
            )
            VALUES (?, ?, ?, 'Confirme', ?)
            """,
            (
                patient_id,
                appointment_date.isoformat(),
                appointment_time.strftime("%H:%M"),
                appointment.note_id
            )
        )

        appointment_id = cursor.lastrowid
        connection.commit()

        result = connection.execute(
            """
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
            JOIN patients ON patients.id = appointments.patient_id
            WHERE appointments.id = ?
            """,
            (appointment_id,)
        ).fetchone()

        return dict(result)

    except HTTPException:
        connection.rollback()
        raise
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
