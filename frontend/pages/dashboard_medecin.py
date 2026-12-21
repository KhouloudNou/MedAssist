
import streamlit as st


def show_dashboard_medecin():

    st.title("Tableau de bord Médecin")

    st.write(
        "Bienvenue dans votre espace médical MediAssist."
    )

    st.divider()

    col1, col2 = st.columns(2)

    with col1:
        st.metric("Total des patients", "—")

    with col2:
        st.metric("Consultations du jour", "—")

    st.divider()

    st.subheader("Gestion médicale")

    col1, col2 = st.columns(2)

    with col1:
        st.info("Consulter les dossiers médicaux des patients.")

    with col2:
        st.info("Consulter les résumés assistés par IA.")

    st.subheader("Notes de consultation")

    st.write(
        "Retrouvez et rédigez les notes des consultations médicales."
    )
