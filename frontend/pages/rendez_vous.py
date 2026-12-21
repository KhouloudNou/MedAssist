
import streamlit as st
from datetime import date

from agent.agent import run_agent, run_agent_controle
from agent.tools import create_appointment
from frontend.services.patient_service import (
    get_patients,
    get_controles_a_planifier
)


def show_rendez_vous():

    st.markdown(
        '<p class="main-title">Rendez-vous</p>',
        unsafe_allow_html=True
    )

    st.markdown(
        '<p class="subtitle">Planification et gestion des rendez-vous.</p>',
        unsafe_allow_html=True
    )

    # =====================================
    # NOTIFICATIONS DES CONTROLES MEDICAUX
    # =====================================

    st.markdown("### Notifications - Contrôles médicaux")

    controles = get_controles_a_planifier()

    if isinstance(controles, dict) and "error" in controles:

        st.error(controles["error"])

    elif not controles:

        st.success("Aucun contrôle médical en attente de planification.")

    else:

        st.warning(
            f"Vous avez {len(controles)} contrôle(s) médical(aux) "
            "à planifier."
        )

        for c in controles:

            with st.container(border=True):

                col1, col2 = st.columns([3, 1])

                with col1:

                    st.markdown(
                        f'**{c["prenom"]} {c["nom"]}**'
                    )

                    st.caption(
                        f'Note de consultation N° {c["note_id"]}'
                    )

                    st.write(
                        f'Téléphone : {c.get("telephone") or "Non renseigné"}'
                    )

                    st.write(
                        f'Date prévue : **{c["date_controle_prevue"]}**'
                    )

                    st.write(
                        f'Délai demandé : {c["delai_controle"]}'
                    )

                with col2:

                    st.markdown("")

                    if st.button(
                        "Planifier",
                        key=f'planifier_controle_{c["note_id"]}',
                        type="primary"
                    ):

                        st.session_state["controle_selectionne"] = c
                        st.session_state.pop("resultat_agent_controle", None)
                        st.session_state["creneau_controle_valide"] = None

                        st.rerun()

    # =====================================
    # RECHERCHE DU CRENEAU DE CONTROLE
    # =====================================

    controle = st.session_state.get("controle_selectionne")

    if controle is not None:

        st.divider()
        st.markdown("#### Planification du contrôle")

        st.info(
            f'Patient : {controle["prenom"]} {controle["nom"]}\n\n'
            f'Date prévue : {controle["date_controle_prevue"]}'
        )

        if st.button(
            "Rechercher les disponibilités",
            type="primary",
            key="rechercher_controle"
        ):

            with st.spinner(
                "MediAssist Agent recherche les disponibilités..."
            ):

                resultat = run_agent_controle(
                    "Rechercher un rendez-vous de contrôle médical.",
                    controle["date_controle_prevue"]
                )

            st.session_state["resultat_agent_controle"] = resultat
            st.session_state["creneau_controle_valide"] = None

            st.rerun()

    # =====================================
    # RESULTAT DE LA RECHERCHE DU CONTROLE
    # =====================================

    resultat_controle = st.session_state.get(
        "resultat_agent_controle"
    )

    if resultat_controle is not None:

        st.markdown("#### MediAssist Agent - Contrôle")

        st.write(resultat_controle["message"])

        slots_controle = resultat_controle["slots"]

        if slots_controle:

            choix_slots = {
                f'{slot["date"]} à {slot["heure"]}': slot
                for slot in slots_controle
            }

            selection_slot = st.radio(
                "Choisir une disponibilité pour le contrôle",
                options=list(choix_slots.keys()),
                key="choix_slot_controle"
            )

            if st.button(
                "Confirmer le créneau du contrôle",
                type="primary",
                key="confirmer_slot_controle"
            ):

                st.session_state["creneau_controle_valide"] = (
                    choix_slots[selection_slot]
                )

                st.rerun()

    # =====================================
    # CONFIRMATION DU RENDEZ-VOUS CONTROLE
    # =====================================

    controle = st.session_state.get("controle_selectionne")

    creneau_controle = st.session_state.get(
        "creneau_controle_valide"
    )

    if controle is not None and creneau_controle is not None:

        st.info(
            f'Contrôle de {controle["prenom"]} {controle["nom"]} : '
            f'{creneau_controle["date"]} à {creneau_controle["heure"]}'
        )

        if st.button(
            "Enregistrer le rendez-vous de contrôle",
            type="primary",
            key="enregistrer_controle"
        ):

            with st.spinner("Enregistrement du contrôle..."):

                resultat = create_appointment(
                    controle["patient_id"],
                    creneau_controle["date"],
                    creneau_controle["heure"],
                    note_id=controle["note_id"]
                )

            if isinstance(resultat, dict) and "error" in resultat:

                st.error(resultat["error"])

            else:

                st.success(
                    "Rendez-vous de contrôle enregistré avec succès !"
                )

                st.session_state.pop("resultat_agent_controle", None)
                st.session_state.pop("controle_selectionne", None)
                st.session_state.pop("creneau_controle_valide", None)

                st.rerun()

    st.divider()

    # =====================================
    # RENDEZ-VOUS CLASSIQUES
    # =====================================

    st.markdown("### Gestion des rendez-vous")
    st.markdown("### Ajouter un rendez-vous")

    col1, col2 = st.columns(2)

    with col1:

        date_rdv = st.date_input(
            "Date souhaitée",
            value=None,
            min_value=date.today(),
            key="date_rdv_classique"
        )

    with col2:

        heure_rdv = st.time_input(
            "Heure souhaitée",
            value=None,
            step=1800,
            key="heure_rdv_classique"
        )

    if st.button(
        "Ajouter un rendez-vous",
        type="primary",
        key="ajouter_rdv_classique"
    ):

        if date_rdv is None or heure_rdv is None:

            st.warning("Veuillez choisir une date et une heure.")

        else:

            date_rdv_texte = date_rdv.isoformat()
            heure_rdv_texte = heure_rdv.strftime("%H:%M")

            with st.spinner(
                "MediAssist Agent recherche les disponibilités..."
            ):

                resultat = run_agent(
                    f"Je souhaite un rendez-vous le "
                    f"{date_rdv_texte} à {heure_rdv_texte}.",
                    date_rdv_texte,
                    heure_rdv_texte
                )

            st.session_state["resultat_agent"] = resultat
            st.session_state["creneau_selectionne"] = None
            st.session_state["creneau_valide"] = None
            st.session_state["rdv_choix_patient"] = False
            st.session_state["recherche_patient_active"] = False
            st.session_state["patient_rdv_trouve"] = None

            st.rerun()

    # =====================================
    # RESULTAT DE L'AGENT - RDV CLASSIQUE
    # =====================================

    if st.session_state.get("resultat_agent") is not None:

        resultat = st.session_state["resultat_agent"]

        st.markdown("### MediAssist Agent")

        st.markdown(resultat["message"])

        slots = resultat["slots"]

        if slots:

            st.markdown("### Choisir un créneau")

            choix = {
                f'{slot["date"]} à {slot["heure"]}': slot
                for slot in slots
            }

            selection = st.radio(
                "Sélectionnez une disponibilité :",
                options=list(choix.keys()),
                key="choix_creneau"
            )

            st.session_state["creneau_selectionne"] = choix[selection]

            if st.button(
                "Continuer avec ce créneau",
                type="primary",
                key="continuer_rdv"
            ):

                st.session_state["creneau_valide"] = choix[selection]
                st.session_state["rdv_choix_patient"] = True

                st.rerun()

    # =====================================
    # CHOIX DU PATIENT - RDV CLASSIQUE
    # =====================================

    if st.session_state.get("rdv_choix_patient", False):

        creneau = st.session_state["creneau_valide"]

        st.divider()

        st.markdown("### Sélection du patient")

        st.info(
            f'Rendez-vous sélectionné : '
            f'{creneau["date"]} à {creneau["heure"]}'
        )

        col1, col2 = st.columns(2)

        with col1:

            if st.button(
                "Nouveau patient",
                use_container_width=True
            ):

                st.session_state["pending_rendez_vous"] = creneau
                st.session_state["patient_id"] = None
                st.session_state["page"] = "Ajouter un patient"

                st.rerun()

        with col2:

            if st.button(
                "Patient existant",
                use_container_width=True
            ):

                st.session_state["recherche_patient_active"] = True

                st.rerun()

    # =====================================
    # RECHERCHE D'UN PATIENT EXISTANT
    # =====================================

    if st.session_state.get("recherche_patient_active", False):

        st.markdown("### Sélectionner un patient existant")

        patients = get_patients()

        if patients is None:

            st.error("Impossible de récupérer la liste des patients.")

        elif isinstance(patients, dict) and "error" in patients:

            st.error(patients["error"])

        elif not patients:

            st.info("Aucun patient enregistré.")

        else:

            patients_par_label = {
                f'{p["prenom"]} {p["nom"]} - '
                f'{p.get("telephone") or "Sans téléphone"} '
                f'(N° {p["id"]})': p
                for p in patients
            }

            choix_patient = st.selectbox(
                "Choisir un patient",
                options=list(patients_par_label.keys()),
                index=None,
                placeholder="Sélectionner un patient...",
                key="selection_patient_existant"
            )

            if st.button(
                "Sélectionner ce patient",
                type="primary"
            ):

                if choix_patient is None:

                    st.warning("Veuillez sélectionner un patient.")

                else:

                    st.session_state["patient_rdv_trouve"] = (
                        patients_par_label[choix_patient]
                    )

                    st.rerun()

    # =====================================
    # CONFIRMATION DU RDV CLASSIQUE
    # =====================================

    patient = st.session_state.get("patient_rdv_trouve")

    if patient:

        st.success(
            f'Patient trouvé : {patient["nom"]} {patient["prenom"]}'
        )

        st.write(
            f'Téléphone : {patient.get("telephone", "")}'
        )

        if st.button(
            "Confirmer et enregistrer le rendez-vous",
            type="primary"
        ):

            creneau = st.session_state["creneau_valide"]

            with st.spinner("Enregistrement du rendez-vous..."):

                resultat = create_appointment(
                    patient["id"],
                    creneau["date"],
                    creneau["heure"]
                )

            if isinstance(resultat, dict) and "error" in resultat:

                st.error(resultat["error"])

            else:

                st.success(
                    "Rendez-vous enregistré avec succès !"
                )

                st.session_state.pop("resultat_agent", None)
                st.session_state.pop("creneau_selectionne", None)
                st.session_state.pop("creneau_valide", None)

                st.session_state["rdv_choix_patient"] = False
                st.session_state["recherche_patient_active"] = False
                st.session_state["patient_rdv_trouve"] = None

                st.session_state["page"] = "Liste des rendez-vous"

                st.rerun()
