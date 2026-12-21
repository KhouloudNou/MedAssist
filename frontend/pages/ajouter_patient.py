
import streamlit as st
from datetime import date, datetime
import re

from frontend.services.patient_service import (
    add_patient,
    get_patient,
    get_patients,
    update_patient
)

from agent.tools import create_appointment


def convertir_date(valeur):

    if not valeur:
        return None

    try:
        return date.fromisoformat(valeur)

    except ValueError:

        try:
            return datetime.strptime(valeur, "%d/%m/%Y").date()

        except ValueError:
            return None


def normaliser_telephone(numero):
    return re.sub(r"\D", "", numero or "")


def show_add_patient():

    patient_id = st.session_state.get("patient_id")
    mode_modification = patient_id is not None

    patient = None

    if mode_modification:

        patient = get_patient(patient_id)

        if patient is None:
            st.error("Impossible de recuperer le patient.")
            return

    titre = "Modifier un patient" if mode_modification else "Ajouter un patient"

    st.markdown(
        f'<p class="main-title">{titre}</p>',
        unsafe_allow_html=True
    )

    st.markdown(
        '<p class="subtitle">Remplissez les informations du patient.</p>',
        unsafe_allow_html=True
    )

    st.write("")

    nom_initial = patient["nom"] if patient else ""
    prenom_initial = patient["prenom"] if patient else ""
    telephone_initial = (patient.get("telephone") or "") if patient else ""
    email_initial = (patient.get("email") or "") if patient else ""
    adresse_initiale = (patient.get("adresse") or "") if patient else ""

    date_initiale = convertir_date(
        patient.get("date_naissance")
    ) if patient else date.today()

    if date_initiale is None:
        date_initiale = date.today()

    with st.form("form_patient"):

        st.subheader("Informations personnelles")

        col1, col2 = st.columns(2)

        with col1:
            nom = st.text_input("Nom *", value=nom_initial)

        with col2:
            prenom = st.text_input("Prénom *", value=prenom_initial)

        col3, col4 = st.columns(2)

        with col3:
            telephone = st.text_input(
                "Téléphone *",
                value=telephone_initial
            )

        with col4:
            email = st.text_input(
                "Email (facultatif)",
                value=email_initial
            )

        adresse = st.text_area(
            "Adresse",
            value=adresse_initiale
        )

        date_naissance = st.date_input(
            "Date de naissance",
            value=date_initiale,
            min_value=date(1900, 1, 1),
            max_value=date.today(),
            format="DD/MM/YYYY"
        )

        st.caption("* Champs obligatoires")
        st.write("")

        if mode_modification:
            bouton = st.form_submit_button(
                "Enregistrer les modifications",
                width="stretch"
            )
        else:
            bouton = st.form_submit_button(
                "Ajouter le patient",
                width="stretch"
            )

    if bouton:

        if not nom.strip() or not prenom.strip():
            st.error("Le nom et le prénom sont obligatoires.")

        elif not telephone.strip():
            st.error("Le numéro de téléphone est obligatoire.")

        elif st.session_state.get("patient_saving", False):
            st.warning("Enregistrement déjà en cours.")

        else:

            patients = get_patients()

            if patients is None:
                st.error("Impossible de verifier les numeros de telephone.")
                return

            nouveau_numero = normaliser_telephone(telephone)

            numero_existe = False

            for p in patients:

                meme_patient = (
                    mode_modification and p["id"] == patient_id
                )

                numero_patient = normaliser_telephone(
                    p.get("telephone")
                )

                if not meme_patient and numero_patient == nouveau_numero:
                    numero_existe = True
                    break

            if numero_existe:

                st.error(
                    "Ce numero de telephone existe deja pour un autre patient."
                )

            else:

                st.session_state["patient_saving"] = True

                patient_data = {
                    "nom": nom.strip(),
                    "prenom": prenom.strip(),
                    "date_naissance": date_naissance.isoformat(),
                    "telephone": telephone.strip(),
                    "email": email.strip() or None,
                    "adresse": adresse.strip() or None
                }

                try:

                    if mode_modification:
                        resultat = update_patient(patient_id, patient_data)
                    else:
                        resultat = add_patient(patient_data)

                    st.session_state["patient_saving"] = False

                    if resultat:

                        # Modification d'un patient existant
                        if mode_modification:

                            st.success("Patient modifié avec succès !")

                            st.session_state["patient_id"] = None
                            st.session_state["page"] = "Gestion des patients"
                            st.rerun()

                        # Nouveau patient avec rendez-vous
                        else:

                            creneau = st.session_state.get(
                                "pending_rendez_vous"
                            )

                            if creneau:

                                rendez_vous = create_appointment(
                                    resultat["id"],
                                    creneau["date"],
                                    creneau["heure"]
                                )

                                if isinstance(rendez_vous, dict) and "error" in rendez_vous:

                                    st.error(
                                        "Patient ajouté, mais erreur lors de "
                                        "l'enregistrement du rendez-vous : "
                                        f"{rendez_vous['error']}"
                                    )

                                else:

                                    st.success(
                                        "Patient et rendez-vous enregistrés "
                                        "avec succès !"
                                    )

                                    st.session_state["pending_rendez_vous"] = None

                                st.session_state["patient_id"] = None
                                st.session_state["page"] = "Rendez-vous"
                                st.rerun()

                            else:

                                st.success("Patient ajouté avec succès !")

                                st.session_state["patient_id"] = None
                                st.session_state["page"] = "Gestion des patients"
                                st.rerun()

                    else:
                        st.error("Erreur lors de l'enregistrement.")

                except Exception as erreur:

                    st.session_state["patient_saving"] = False
                    st.error(f"Erreur : {erreur}")

    if st.button("Retour à la liste des patients"):

        st.session_state["patient_id"] = None
        st.session_state["page"] = "Gestion des patients"
        st.rerun()
