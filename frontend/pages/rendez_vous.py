
import streamlit as st
from datetime import date

from agent.agent import run_agent_controle
from agent.tools import create_appointment
from agent.appointment_chat import initial_state, process_appointment_message, confirmer_rendez_vous
from frontend.services.patient_service import get_controles_a_planifier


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
    st.markdown("### Prise de rendez-vous avec MediAssist")
    st.caption(
        "Décris naturellement la demande. L'assistant consulte le calendrier, "
        "t'aide à choisir un créneau et prépare le rendez-vous."
    )

    if "appointment_chat_state" not in st.session_state:
        st.session_state["appointment_chat_state"] = initial_state()
    if "appointment_chat_history" not in st.session_state:
        st.session_state["appointment_chat_history"] = []

    state = st.session_state["appointment_chat_state"]
    history = st.session_state["appointment_chat_history"]

    if st.button("Nouvelle conversation", key="reset_appointment_chat"):
        st.session_state["appointment_chat_state"] = initial_state()
        st.session_state["appointment_chat_history"] = []
        st.rerun()

    for message in history:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

    user_message = st.chat_input(
        "Ex. : Je voudrais un rendez-vous jeudi vers 10h..."
    )

    if user_message:
        history.append({"role": "user", "content": user_message})
        with st.spinner("MediAssist réfléchit et consulte les outils nécessaires..."):
            answer, state = process_appointment_message(
                user_message,
                state,
                history[:-1]
            )
        history.append({"role": "assistant", "content": answer})
        st.session_state["appointment_chat_state"] = state
        st.session_state["appointment_chat_history"] = history
        st.rerun()

    state = st.session_state["appointment_chat_state"]
    if state.get("ready_to_confirm"):
        slot = state.get("selected_slot") or {}
        patient = state.get("patient") or state.get("new_patient") or {}

        st.divider()
        st.markdown("#### Récapitulatif avant enregistrement")
        st.write(f"**Patient :** {patient.get('prenom', '')} {patient.get('nom', '')}")
        st.write(f"**Téléphone :** {patient.get('telephone') or 'Non renseigné'}")
        st.write(f"**Email :** {patient.get('email') or 'Non renseigné'}")
        st.write(f"**Date :** {slot.get('date', '')}")
        st.write(f"**Heure :** {slot.get('heure', '')}")
        st.warning("Aucune donnée n'est encore enregistrée. Confirme uniquement si le récapitulatif est correct.")

        confirm_col, cancel_col = st.columns(2)
        with confirm_col:
            if st.button(
                "Confirmer et enregistrer le rendez-vous",
                type="primary",
                key="confirm_chat_appointment",
                use_container_width=True
            ):
                with st.spinner("Vérification finale et enregistrement..."):
                    result = confirmer_rendez_vous(state)
                if isinstance(result, dict) and result.get("error"):
                    st.error(result["error"])
                    if result.get("status_code") == 409:
                        state["selected_slot"] = None
                        state["slots"] = []
                        state["ready_to_confirm"] = False
                        st.session_state["appointment_chat_state"] = state
                        st.session_state["appointment_chat_history"].append({
                            "role": "assistant",
                            "content": "Ce créneau vient d'être réservé. Donne-moi une autre date ou demande-moi de rechercher les prochaines disponibilités."
                        })
                else:
                    st.success(
                        f"Rendez-vous enregistré : {result.get('date_rendez_vous')} "
                        f"à {result.get('heure_rendez_vous')}."
                    )
                    st.session_state["appointment_chat_state"] = initial_state()
                    st.session_state["appointment_chat_history"].append({
                        "role": "assistant",
                        "content": "Le rendez-vous a été enregistré avec succès."
                    })
                st.rerun()
        with cancel_col:
            if st.button(
                "Annuler",
                key="cancel_chat_appointment",
                use_container_width=True
            ):
                st.session_state["appointment_chat_state"] = initial_state()
                st.session_state["appointment_chat_history"] = []
                st.info("La préparation du rendez-vous a été annulée. Aucun enregistrement n'a été effectué.")
                st.rerun()
