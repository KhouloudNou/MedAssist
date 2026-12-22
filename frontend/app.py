
import sys
from pathlib import Path
import streamlit as st
import extra_streamlit_components as stx

PROJECT_ROOT = Path(__file__).resolve().parent.parent

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


# =========================
# IMPORTS
# =========================

from frontend.components.style import apply_style
from frontend.components.sidebar import render_sidebar
from frontend.components.sidebar_medecin import render_sidebar_medecin

from frontend.pages.login import afficher_login

from frontend.pages.liste_rendez_vous import show_rendez_vous_liste
from frontend.pages.dashboard import show_dashboard
from frontend.pages.ajouter_patient import show_add_patient
from frontend.pages.rendez_vous import show_rendez_vous
from frontend.pages.dossiers_medicaux import show_dossiers_medicaux
from frontend.pages.importation_analyses import show_importation_analyses

from frontend.pages.dashboard_medecin import show_dashboard_medecin
from frontend.pages.dossiers_patients_medecin import show_dossiers_patients_medecin
from frontend.pages.notes_consultation import show_notes_consultation

from frontend.services.patient_service import (
    verify_session,
    logout_user
)


# =========================
# CONFIGURATION
# =========================

st.set_page_config(
    page_title="MediAssist",
    layout="wide"
)

apply_style()

cookie_manager = stx.CookieManager(
    key="mediassist_cookie_manager"
)

# Lecture unique des cookies
cookies = cookie_manager.get_all()


# =========================
# INITIALISATION
# =========================

if "user" not in st.session_state:
    st.session_state["user"] = None

if "session_token" not in st.session_state:
    st.session_state["session_token"] = None

if "page" not in st.session_state:
    st.session_state["page"] = "Tableau de bord"

if "patient_id" not in st.session_state:
    st.session_state["patient_id"] = None

# =========================
# RESTAURATION DE SESSION
# =========================

if st.session_state["user"] is None:

    token = st.context.cookies.get("mediassist_session")

    if token:

        resultat = verify_session(token)

        if resultat is not None:

            st.session_state["user"] = {
                "username": resultat["username"],
                "role": resultat["role"]
            }

            st.session_state["session_token"] = token

        else:

            try:
                cookie_manager.delete("mediassist_session")
            except KeyError:
                pass

            st.session_state["user"] = None
            st.session_state["session_token"] = None


# =========================
# DECONNEXION
# =========================

def deconnexion():

    token = st.session_state.get("session_token")

    if token:
        logout_user(token)

    try:
        cookie_manager.delete("mediassist_session")
    except KeyError:
        pass

    st.session_state["user"] = None
    st.session_state["session_token"] = None
    st.session_state["page"] = "Tableau de bord"
    st.session_state["patient_id"] = None

    st.session_state.pop("menu_medecin", None)

    st.rerun()


# =========================
# ESPACE SECRETAIRE
# =========================

def afficher_espace_secretaire():

    with st.sidebar:

        st.markdown(
            f"Connecté : {st.session_state['user']['username']}"
        )

        if st.button(
            "Déconnexion",
            key="deconnexion_secretaire",
            use_container_width=True
        ):
            deconnexion()

    selected_page = render_sidebar()

    if st.session_state.pop(
        "ouvrir_liste_depuis_notification", False
    ):
        pass

    elif st.session_state["page"] != "Ajouter un patient":
        st.session_state["page"] = selected_page

    current_page = st.session_state["page"]

    if current_page == "Tableau de bord":
        show_dashboard()

    elif current_page == "Ajouter un patient":
        show_add_patient()

    elif current_page == "Rendez-vous":
        show_rendez_vous()

    elif current_page == "Dossiers médicaux":
        show_dossiers_medicaux()

    elif current_page == "Importation des analyses":
        show_importation_analyses()

    elif current_page == "Liste des rendez-vous":
        show_rendez_vous_liste()


# =========================
# ESPACE MEDECIN
# =========================

def afficher_espace_medecin():

    with st.sidebar:

        st.markdown(
            f"Connecté : {st.session_state['user']['username']}"
        )

        if st.button(
            "Déconnexion",
            key="deconnexion_medecin",
            use_container_width=True
        ):
            deconnexion()

    selected_page = render_sidebar_medecin()

    if selected_page == "Tableau de bord":
        show_dashboard_medecin()

    elif selected_page == "Dossiers des patients":
        show_dossiers_patients_medecin()

    elif selected_page == "Notes de consultation":
        show_notes_consultation()


# =========================
# APPLICATION PRINCIPALE
# =========================

def main():

    if st.session_state["user"] is None:

        afficher_login(cookie_manager)
        return

    role = st.session_state["user"]["role"]

    if role == "secretaire":

        afficher_espace_secretaire()

    elif role == "medecin":

        afficher_espace_medecin()

    else:

        st.error("Rôle utilisateur non reconnu.")
        deconnexion()


main()
