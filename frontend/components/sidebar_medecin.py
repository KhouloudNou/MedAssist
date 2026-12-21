
import streamlit as st


def render_sidebar_medecin():

    with st.sidebar:

        st.markdown("## MediAssist")
        st.markdown("### Espace Médecin")

        st.divider()

        page = st.radio(
            "Navigation",
            [
                "Tableau de bord",
                "Dossiers des patients",
                "Notes de consultation"
            ],
            key="menu_medecin"
        )

    return page
