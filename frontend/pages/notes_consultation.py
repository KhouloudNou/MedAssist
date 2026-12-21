
import streamlit as st
from datetime import date, datetime, timedelta

from frontend.services.patient_service import (
    get_rendez_vous,
    add_note_consultation,
    get_notes_consultation
)


def show_notes_consultation():

    st.markdown(
        '<p class="main-title">Notes de consultation</p>',
        unsafe_allow_html=True
    )

    st.markdown(
        '<p class="subtitle">'
        'Consulter et enregistrer les observations du medecin.'
        '</p>',
        unsafe_allow_html=True
    )

    # =========================
    # RECUPERER LES RENDEZ-VOUS
    # =========================

    rendez_vous = get_rendez_vous()

    if rendez_vous is None:
        st.error("Impossible de recuperer les rendez-vous.")
        return

    aujourd_hui = date.today()
    aujourd_hui_str = aujourd_hui.isoformat()
    maintenant = datetime.now()

    patients_disponibles = {}

    # =========================
    # FILTRER LES PATIENTS
    # =========================

    for rdv in rendez_vous:

        if rdv["date_rendez_vous"] != aujourd_hui_str:
            continue

        try:
            heure_rdv = datetime.strptime(
                rdv["heure_rendez_vous"][:5],
                "%H:%M"
            ).time()

        except (ValueError, TypeError):
            continue

        debut_consultation = datetime.combine(
            aujourd_hui,
            heure_rdv
        )

        fin_consultation = (
            debut_consultation + timedelta(minutes=30)
        )

        # La consultation est disponible pendant 30 minutes
        if not (
            debut_consultation <= maintenant < fin_consultation
        ):
            continue

        patient_id = rdv["patient_id"]

        # Recuperer l'historique du patient
        notes = get_notes_consultation(patient_id)

        if notes is None:
            continue

        # Verifier si une note existe deja aujourd'hui
        deja_consulte = any(
            note["date_consultation"][:10] == aujourd_hui_str
            for note in notes
        )

        if deja_consulte:
            continue

        # Eviter les doublons du meme patient
        if patient_id not in patients_disponibles:

            nom_complet = (
                f"{rdv['nom']} {rdv['prenom']}"
            )

            patients_disponibles[patient_id] = {
                "nom": nom_complet,
                "heure": rdv["heure_rendez_vous"]
            }

    st.divider()

    # =========================
    # PATIENTS EN ATTENTE
    # =========================

    st.subheader("Patients en attente de consultation")

    if not patients_disponibles:
        st.info(
            "Aucun patient disponible pour une consultation "
            "pour le moment."
        )
        return

    patients_dict = {
        (
            f"{patient['nom']} - "
            f"{patient['heure']}"
        ): patient_id
        for patient_id, patient in patients_disponibles.items()
    }

    patient_selectionne = st.selectbox(
        "Selectionner le patient",
        list(patients_dict.keys())
    )

    patient_id = patients_dict[patient_selectionne]

    st.divider()

    # =========================
    # NOUVELLE NOTE
    # =========================

    st.subheader("Nouvelle note de consultation")

    with st.form("form_note_consultation"):

        date_consultation = st.date_input(
            "Date de consultation",
            value=date.today()
        )

        observations = st.text_area(
            "Observations du medecin",
            placeholder="Saisir les observations de la consultation..."
        )

        delai_controle = st.text_input(
            "Delai du prochain controle (facultatif)",
            placeholder="Exemple : dans 1 mois"
        )

        enregistrer = st.form_submit_button(
            "Enregistrer la note"
        )

        if enregistrer:

            if not observations.strip():
                st.warning("Veuillez saisir les observations.")

            else:

                note_data = {
                    "patient_id": patient_id,
                    "date_consultation": date_consultation.isoformat(),
                    "observations": observations.strip(),
                    "delai_controle": delai_controle.strip() or None
                }

                resultat = add_note_consultation(note_data)

                if resultat:
                    st.success(
                        "Note de consultation enregistree avec succes."
                    )
                    st.rerun()

                else:
                    st.error(
                        "Erreur lors de l'enregistrement de la note."
                    )

    st.divider()

    # =========================
    # HISTORIQUE DES CONSULTATIONS
    # =========================

    st.subheader("Historique des consultations")

    notes = get_notes_consultation(patient_id)

    if notes is None:
        st.error("Impossible de recuperer l'historique.")

    elif not notes:
        st.info("Aucune note de consultation pour ce patient.")

    else:

        for note in notes:

            with st.expander(
                f"Consultation du {note['date_consultation']}"
            ):

                st.write("**Observations :**")
                st.write(note["observations"])

                if note.get("delai_controle"):
                    st.write(
                        "**Prochain controle :** "
                        + note["delai_controle"]
                    )
