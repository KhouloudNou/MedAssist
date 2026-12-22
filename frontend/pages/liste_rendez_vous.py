
import streamlit as st
from datetime import datetime

from frontend.services.patient_service import (
    get_rendez_vous,
    delete_rendez_vous
)

from agent.tools import get_tomorrow_appointments
from agent.agent_actions import run_agent_envoyer_rappel_patient


def show_rendez_vous_liste():

    st.markdown("""
        <link rel="stylesheet"
        href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.5.0/css/all.min.css">

        <style>
        .section-title {
            color: #24566b;
            font-size: 21px;
            font-weight: 700;
            margin-bottom: 12px;
        }

        .section-icon {
            color: #168b91;
            margin-right: 9px;
        }

        .page-subtitle {
            color: #647b86;
            font-size: 14px;
            margin-bottom: 22px;
        }

        .rdv-date {
            background: #eaf7f8;
            color: #168b91;
            border-radius: 12px;
            padding: 12px;
            text-align: center;
            font-weight: 700;
        }

        div.stButton > button {
            border-radius: 10px;
        }
        </style>
    """, unsafe_allow_html=True)

    st.markdown(
        '<div class="section-title">'
        '<i class="fa-solid fa-calendar-check section-icon"></i>'
        'Liste des rendez-vous</div>',
        unsafe_allow_html=True
    )

    st.markdown(
        '<div class="page-subtitle">'
        'Consulter, rechercher et gérer les rendez-vous des patients.'
        '</div>',
        unsafe_allow_html=True
    )

    # =====================================
    # RAPPELS DE DEMAIN
    # =====================================

    st.markdown(
        '<div class="section-title">'
        '<i class="fa-solid fa-bell section-icon"></i>'
        'Rappels des rendez-vous de demain</div>',
        unsafe_allow_html=True
    )

    rappels = get_tomorrow_appointments()

    if isinstance(rappels, list):
        rappels = [
            rdv for rdv in rappels
            if rdv.get("statut_rappel") not in ["Envoye", "Envoyé"]
        ]

    if isinstance(rappels, dict) and "error" in rappels:

        st.error("Impossible de récupérer les rappels.")

    elif not rappels:

        st.info("Aucun rendez-vous prévu pour demain.")

    else:

        st.caption(f"{len(rappels)} rendez-vous prévu(s) demain.")

        for rdv in rappels:

            with st.container(border=True):

                col1, col2 = st.columns([3, 2])

                with col1:

                    st.markdown(
                        f"**{rdv['prenom']} {rdv['nom']}**"
                    )

                    st.caption(
                        f"Rendez-vous N° {rdv['appointment_id']}"
                    )

                    st.caption(
                        f"{rdv['date_rendez_vous']} "
                        f"à {rdv['heure_rendez_vous']}"
                    )

                with col2:

                    if rdv.get("statut_rappel") in ["Envoye", "Envoyé"]:

                        st.success("Rappel déjà envoyé")

                    elif rdv.get("email"):

                        st.caption(f"Email : {rdv['email']}")

                        if st.button(
                            "Envoyer le rappel par email",
                            key=f"envoyer_rappel_{rdv['appointment_id']}",
                            type="primary",
                            use_container_width=True
                        ):

                            with st.spinner("Envoi en cours..."):

                                succes, message = run_agent_envoyer_rappel_patient(
                                    rdv["appointment_id"],
                                    confirmation_secretaire=True
                                )

                            if succes:

                                st.success(message)
                                st.rerun()

                            else:

                                st.error(message)

                    else:

                        st.warning("Aucune adresse email")

                        st.info(
                            f"Téléphone : "
                            f"{rdv.get('telephone') or 'Non renseigné'}"
                        )

    st.divider()

    # =====================================
    # TOUS LES RENDEZ-VOUS A VENIR
    # =====================================

    st.markdown(
        '<div class="section-title">'
        '<i class="fa-solid fa-list section-icon"></i>'
        'Rendez-vous à venir</div>',
        unsafe_allow_html=True
    )

    rendez_vous = get_rendez_vous()

    if rendez_vous is None:
        st.error("Impossible de contacter le serveur FastAPI.")
        return

    if isinstance(rendez_vous, dict) and "error" in rendez_vous:
        st.error(rendez_vous["error"])
        return

    if not rendez_vous:
        st.info("Aucun rendez-vous enregistré.")
        return

    # =====================================
    # FILTRER LES RENDEZ-VOUS PASSES
    # =====================================

    maintenant = datetime.now()

    rendez_vous_a_venir = []

    for rdv in rendez_vous:

        date_heure = datetime.fromisoformat(
            f"{rdv['date_rendez_vous']}T{rdv['heure_rendez_vous']}"
        )

        if date_heure >= maintenant:
            rendez_vous_a_venir.append(rdv)

    if not rendez_vous_a_venir:
        st.info("Aucun rendez-vous à venir.")
        return

    # =====================================
    # BARRE DE RECHERCHE
    # =====================================

    recherche = st.text_input(
        "Rechercher un rendez-vous",
        placeholder="Rechercher par nom, prénom ou téléphone..."
    )

    rendez_vous_filtres = [
        rdv for rdv in rendez_vous_a_venir
        if recherche.lower() in (
            str(rdv.get("nom", "")) + " " +
            str(rdv.get("prenom", "")) + " " +
            str(rdv.get("telephone", ""))
        ).lower()
    ]

    rendez_vous_filtres.sort(
        key=lambda rdv: datetime.fromisoformat(
            f"{rdv['date_rendez_vous']}T{rdv['heure_rendez_vous']}"
        )
    )

    st.markdown(
        f"**{len(rendez_vous_filtres)} rendez-vous trouvé(s)**"
    )

    # =====================================
    # AFFICHAGE DES RENDEZ-VOUS
    # =====================================

    if not rendez_vous_filtres:

        st.info("Aucun résultat ne correspond à votre recherche.")

    else:

        for rdv in rendez_vous_filtres:

            date_rdv = datetime.strptime(
                rdv["date_rendez_vous"],
                "%Y-%m-%d"
            ).strftime("%d/%m/%Y")

            with st.container(border=True):

                col1, col2, col3 = st.columns([3, 1.5, 1.5])

                with col1:

                    st.markdown(
                        f"**{rdv['prenom']} {rdv['nom']}**"
                    )

                    st.caption(f"Rendez-vous N° {rdv['id']}")

                    st.caption(
                        f"Téléphone : "
                        f"{rdv.get('telephone') or 'Non renseigné'}"
                    )

                    st.caption(
                        f"Email : "
                        f"{rdv.get('email') or 'Non renseigné'}"
                    )

                    st.caption(
                        f"Statut : "
                        f"{rdv.get('statut', 'Non renseigné')}"
                    )

                with col2:

                    st.markdown(
                        f"""
                        <div class="rdv-date">
                            <div>{date_rdv}</div>
                            <div>{rdv['heure_rendez_vous']}</div>
                        </div>
                        """,
                        unsafe_allow_html=True
                    )

                with col3:

                    if st.button(
                        "Modifier",
                        key=f"modifier_rdv_{rdv['id']}",
                        use_container_width=True
                    ):

                        st.session_state["rdv_a_modifier"] = rdv
                        st.session_state["page"] = "Rendez-vous"
                        st.rerun()

                    if st.button(
                        "Supprimer",
                        key=f"supprimer_rdv_{rdv['id']}",
                        use_container_width=True
                    ):

                        st.session_state[
                            "confirmation_suppression_rdv"
                        ] = rdv["id"]

                # Confirmation de suppression
                if st.session_state.get(
                    "confirmation_suppression_rdv"
                ) == rdv["id"]:

                    st.warning(
                        f"Confirmer la suppression du rendez-vous de "
                        f"{rdv['prenom']} {rdv['nom']} ?"
                    )

                    col_confirm, col_cancel = st.columns(2)

                    with col_confirm:

                        if st.button(
                            "Oui, supprimer",
                            key=f"confirmer_rdv_{rdv['id']}",
                            type="primary"
                        ):

                            resultat = delete_rendez_vous(rdv["id"])

                            if resultat:

                                st.session_state.pop(
                                    "confirmation_suppression_rdv",
                                    None
                                )

                                st.success(
                                    "Rendez-vous supprimé avec succès."
                                )

                                st.rerun()

                            else:

                                st.error(
                                    "Erreur lors de la suppression."
                                )

                    with col_cancel:

                        if st.button(
                            "Annuler",
                            key=f"annuler_rdv_{rdv['id']}"
                        ):

                            st.session_state.pop(
                                "confirmation_suppression_rdv",
                                None
                            )

                            st.rerun()
