
import streamlit as st
from pathlib import Path

from frontend.services.patient_service import get_patients


def show_dossiers_medicaux():

    st.markdown(
        '<p class="main-title">Dossiers médicaux</p>',
        unsafe_allow_html=True
    )

    st.markdown(
        '<p class="subtitle">Consultation et suivi des dossiers médicaux.</p>',
        unsafe_allow_html=True
    )

    st.write("")

    patients = get_patients()

    if patients is None:
        st.error("Impossible de récupérer les patients.")
        return

    dossier_analyses = (
        Path(__file__).resolve().parents[2]
        / "uploads"
        / "analyses"
    )

    patients_avec_documents = []

    for patient in patients:

        dossier_patient = (
            dossier_analyses / f"patient_{patient['id']}"
        )

        if dossier_patient.exists():

            fichiers = [
                fichier for fichier in dossier_patient.iterdir()
                if fichier.is_file()
            ]

            if fichiers:
                patients_avec_documents.append(
                    (patient, fichiers)
                )

    st.subheader("Dossiers des patients")

    if not patients_avec_documents:
        st.info("Aucun document médical importé.")
        return

    recherche = st.text_input("Rechercher un patient")

    for patient, fichiers in patients_avec_documents:

        nom_complet = f"{patient['prenom']} {patient['nom']}"

        if recherche.lower() in nom_complet.lower():

            with st.expander(nom_complet, expanded=False):

                st.markdown("### Analyses médicales")

                for fichier in fichiers:

                    if fichier.suffix.lower() in [".png", ".jpg", ".jpeg"]:

                        st.image(
                            str(fichier),
                            caption="Analyse médicale",
                            use_container_width=True
                        )

                    elif fichier.suffix.lower() == ".pdf":

                        st.info("Document PDF importé : " + fichier.name)
