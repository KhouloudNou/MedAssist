
import streamlit as st
from pathlib import Path
from datetime import date, datetime, timedelta

from frontend.services.patient_service import get_rendez_vous


def show_dossiers_patients_medecin():

    st.markdown(
        '<p class="main-title">Dossiers des patients</p>',
        unsafe_allow_html=True
    )

    st.markdown(
        '<p class="subtitle">'
        'Consulter les documents médicaux et les résumés IA.'
        '</p>',
        unsafe_allow_html=True
    )

    # =========================
    # RENDEZ-VOUS D'AUJOURD'HUI
    # =========================

    rendez_vous = get_rendez_vous()

    if rendez_vous is None:
        st.error("Impossible de récupérer les rendez-vous.")
        return

    aujourd_hui = date.today().isoformat()
    heure_actuelle = datetime.now().time()

    patients_aujourd_hui = []

    for rdv in rendez_vous:

        if rdv["date_rendez_vous"] != aujourd_hui:
            continue

        try:
            heure_rdv = datetime.strptime(
                rdv["heure_rendez_vous"][:5],
                "%H:%M"
            ).time()

        except (ValueError, TypeError):
            continue

        debut_consultation = datetime.combine(
            date.today(),
            heure_rdv
        )
        fin_consultation = debut_consultation + timedelta(minutes=30)

        # Garder les rendez-vous a venir et les consultations en cours
        if datetime.now() < fin_consultation:
            patients_aujourd_hui.append(rdv)

    st.subheader("Patients ayant un rendez-vous aujourd'hui")

    if not patients_aujourd_hui:
        st.info("Aucun rendez-vous restant pour aujourd'hui.")
        return

    # =========================
    # SELECTION DU PATIENT
    # =========================

    patients_dict = {}

    for rdv in patients_aujourd_hui:

        patient_id = rdv["patient_id"]

        label = (
            f"{rdv['prenom']} {rdv['nom']} "
            f"- {rdv['heure_rendez_vous']} "
            f"(ID : {patient_id})"
        )

        patients_dict[label] = rdv

    selection = st.selectbox(
        "Sélectionner un patient :",
        list(patients_dict.keys())
    )

    patient = patients_dict[selection]
    patient_id = patient["patient_id"]

    st.success("Patient sélectionné")

    st.write(f"**Nom :** {patient['prenom']} {patient['nom']}")
    st.write(f"**Téléphone :** {patient['telephone']}")
    st.write(f"**Rendez-vous :** {patient['heure_rendez_vous']}")
    st.write(f"**ID patient :** {patient_id}")

    st.divider()

    # =========================
    # DOSSIER DU PATIENT
    # =========================

    dossier = (
        Path(__file__).resolve().parents[2]
        / "uploads"
        / "analyses"
        / f"patient_{patient_id}"
    )

    st.subheader("Documents et analyses médicales")

    if not dossier.exists():
        st.info("Aucun document médical enregistré.")
        return

    documents = [
        fichier for fichier in dossier.iterdir()
        if fichier.is_file()
        and fichier.suffix.lower() in [".pdf", ".png", ".jpg", ".jpeg"]
    ]

    if not documents:
        st.info("Aucun document médical enregistré.")
        return

    # =========================
    # DOCUMENTS ORIGINAUX
    # =========================

    for document in sorted(documents):

        st.markdown(f"**Document : {document.name}**")

        if document.suffix.lower() == ".pdf":

            st.info("Document PDF")

            st.download_button(
                label="Ouvrir / Télécharger le document PDF",
                data=document.read_bytes(),
                file_name=document.name,
                mime="application/pdf",
                key=f"pdf_{document.name}"
            )

        else:

            st.image(
                str(document),
                caption=document.name,
                width=500
            )

        st.divider()

    # =========================
    # RESUME IA
    # =========================

    st.subheader("Résumé des analyses généré par IA")

    chemin_resume = dossier / f"resume_ia_{patient_id}.txt"

    if chemin_resume.exists():

        resume = chemin_resume.read_text(encoding="utf-8")

        st.markdown(resume)

        st.warning(
            "Ce résumé est une aide à la lecture documentaire. "
            "Le médecin doit vérifier toutes les informations "
            "avec les documents originaux."
        )

    else:

        st.info("Aucun résumé IA disponible pour ce patient.")
