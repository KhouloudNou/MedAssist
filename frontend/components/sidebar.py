
import streamlit as st


def update_page():
    st.session_state["page"] = st.session_state["menu_secretaire"]


def render_sidebar():

    with st.sidebar:

        st.markdown(
    """
<div class="logo-box">
    <i class="fa-solid fa-hospital"
       style="font-size: 34px; color: #2878A8;"></i>
    <h2>MediAssist</h2>
    <p>Gestion des dossiers médicaux</p>
</div>
    """,
    unsafe_allow_html=True
)

        st.markdown(
            '<p class="nav-title">MENU PRINCIPAL</p>',
            unsafe_allow_html=True
        )

        if st.session_state.get("page") == "Ajouter un patient":
            st.session_state["menu_secretaire"] = "Gestion des patients"

        page = st.radio(
            "Navigation",
            [
                "Tableau de bord",
                "Rendez-vous",
                "Liste des rendez-vous",
                "Dossiers médicaux",
                "Importation des analyses"
            ],
            label_visibility="collapsed",
            key="menu_secretaire",
            on_change=update_page
        )

        st.markdown(
            '<div class="sidebar-footer">'
            '<i class="fa-solid fa-user"></i>'
            '<p>Espace Secrétaire</p>'
            '<p>MediAssist © 2026</p>'
            '</div>',
            unsafe_allow_html=True
        )

    return page
