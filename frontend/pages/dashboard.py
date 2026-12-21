
import streamlit as st

from agent.tools import get_tomorrow_appointments


def show_dashboard():

    # =========================
    # INITIALISATION
    # =========================

    if "notifications_supprimees" not in st.session_state:
        st.session_state["notifications_supprimees"] = set()

    if "notification_email_supprimee" not in st.session_state:
        st.session_state["notification_email_supprimee"] = False

    # =========================
    # STYLE
    # =========================

    st.markdown("""
        <style>
        .notification-card {
            background: #ffffff;
            border-left: 5px solid #20a5a5;
            border-radius: 14px;
            padding: 16px 20px;
            margin-bottom: 12px;
            box-shadow: 0 3px 12px rgba(40, 120, 168, 0.09);
        }

        .notification-name {
            color: #24566b;
            font-size: 17px;
            font-weight: 700;
        }

        .notification-info {
            color: #647b86;
            font-size: 14px;
            margin-top: 6px;
        }

        .reminder-box {
            background: #e9f8f8;
            border: 1px solid #bce7e5;
            border-radius: 15px;
            padding: 18px 22px;
            margin-bottom: 18px;
        }

        .reminder-title {
            color: #168b91;
            font-size: 19px;
            font-weight: 700;
            margin-bottom: 8px;
        }

        /* Notification email cliquable */
        div[class*="st-key-notification_emails"] button {
            width: 100%;
            min-height: 100px;
            white-space: pre-wrap;
            text-align: left;
            background: #e9f8f8;
            color: #24566b;
            border: 1px solid #bce7e5;
            border-left: 5px solid #20a5a5;
            border-radius: 15px;
            padding: 18px 22px;
            font-weight: 600;
        }

        div[class*="st-key-notification_emails"] button:hover {
            background: #d8f1f0;
            border-color: #20a5a5;
            color: #168b91;
        }

        /* Notifications téléphone cliquables */
        div[class*="st-key-notification_appel"] button {
            width: 100%;
            min-height: 75px;
            white-space: normal;
            text-align: left;
            background: white;
            color: #24566b;
            border: 1px solid #bce7e5;
            border-left: 5px solid #20a5a5;
            border-radius: 14px;
            padding: 14px 18px;
            font-weight: 600;
        }

        div[class*="st-key-notification_appel"] button:hover {
            background: #e9f8f8;
            color: #168b91;
            border-color: #20a5a5;
        }

        /* Cartes Dashboard */
        .card {
            background: white;
            border-radius: 15px;
            padding: 25px;
            box-shadow: 0 3px 12px rgba(40, 120, 168, 0.09);
            min-height: 140px;
        }

        .card i {
            color: #20a5a5;
            font-size: 25px;
        }

        .card h3 {
            color: #24566b;
        }

        .card p {
            color: #647b86;
        }
        </style>
    """, unsafe_allow_html=True)

    # =========================
    # TITRE
    # =========================

    st.markdown(
        '<p class="main-title">Tableau de bord</p>',
        unsafe_allow_html=True
    )

    st.markdown(
        '<p class="subtitle">Bienvenue dans votre espace secrétaire MediAssist.</p>',
        unsafe_allow_html=True
    )

    st.write("")

  
    # =========================
    # NOTIFICATIONS DEMAIN
    # =========================

    st.markdown("## Notifications")

    rendez_vous_demain = get_tomorrow_appointments()

    if isinstance(rendez_vous_demain, dict) and "error" in rendez_vous_demain:

        st.error(rendez_vous_demain["error"])

    elif not rendez_vous_demain:

        st.success("Aucun rendez-vous prévu pour demain.")

    else:

        # Emails pas encore envoyés
        emails = [
            rdv for rdv in rendez_vous_demain
            if rdv.get("email")
            and rdv.get("statut_rappel") not in ["Envoye", "Envoyé"]
        ]

        # Patients sans email
        appels = [
            rdv for rdv in rendez_vous_demain
            if not rdv.get("email")
        ]

        # =========================
        # NOTIFICATION EMAIL
        # =========================

        if emails:

            if st.button(
                f"Rappels par email\n\n"
                f"{len(emails)} rendez-vous avec email sont prévus demain.\n"
                f"Cliquez pour consulter la liste des rendez-vous.",
                key="notification_emails",
                use_container_width=True
            ):

                st.session_state["notification_email_supprimee"] = True
                st.session_state["page"] = "Liste des rendez-vous"
                st.session_state["ouvrir_liste_depuis_notification"] = True

                st.rerun()

        # =========================
        # NOTIFICATIONS TELEPHONE
        # =========================

        appels_visibles = [
            rdv for rdv in appels
            if rdv["appointment_id"]
            not in st.session_state["notifications_supprimees"]
        ]

        for rdv in appels_visibles:

            appointment_id = rdv["appointment_id"]

            texte = (
                f"{rdv['prenom']} {rdv['nom']} | "
                f"Demain à {rdv['heure_rendez_vous']} | "
                f"{rdv.get('telephone') or 'Téléphone non renseigné'} | "
                "Aucun email enregistré"
            )

            if st.button(
                texte,
                key=f"notification_appel_{appointment_id}",
                use_container_width=True
            ):

                st.session_state["notifications_supprimees"].add(
                    appointment_id
                )

                st.rerun()

        if not emails and not appels_visibles:
            st.success("Aucune notification en attente.")


    # =========================
    # CARTES DU DASHBOARD
    # =========================

    st.write("")

    col1, col2 = st.columns(2)

    with col1:
        st.markdown("""
            <div class="card">
                <i class="fa-solid fa-users"></i>
                <h3>Patients</h3>
                <p>Consulter et gérer les patients.</p>
            </div>
        """, unsafe_allow_html=True)

    with col2:
        st.markdown("""
            <div class="card">
                <i class="fa-solid fa-calendar-check"></i>
                <h3>Rendez-vous</h3>
                <p>Organiser les rendez-vous.</p>
            </div>
        """, unsafe_allow_html=True)

    st.write("")

    col3, col4 = st.columns(2)

    with col3:
        st.markdown("""
            <div class="card">
                <i class="fa-solid fa-folder-open"></i>
                <h3>Dossiers médicaux</h3>
                <p>Accéder aux dossiers des patients.</p>
            </div>
        """, unsafe_allow_html=True)

    with col4:
        st.markdown("""
            <div class="card">
                <i class="fa-solid fa-file-medical"></i>
                <h3>Analyses médicales</h3>
                <p>Importer les analyses médicales.</p>
            </div>
        """, unsafe_allow_html=True)
