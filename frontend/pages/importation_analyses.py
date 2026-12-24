
import streamlit as st
from datetime import datetime, timedelta
from pathlib import Path
from uuid import uuid4
from io import BytesIO

import pymupdf
import pytesseract
from PIL import Image

from frontend.services.patient_service import get_rendez_vous
from agent.agent_actions import run_agent_resume_analyses


# Chemin de Tesseract
pytesseract.pytesseract.tesseract_cmd = (
    r"C:\Program Files\Tesseract-OCR\tesseract.exe"
)


# =====================================
# EXTRACTION DU TEXTE
# =====================================

def extraire_texte(chemin):

    texte_complet = ""

    if chemin.suffix.lower() == ".pdf":

        pdf = pymupdf.open(str(chemin))

        for page in pdf:

            pix = page.get_pixmap(dpi=200, alpha=False)

            image = Image.open(
                BytesIO(pix.tobytes("png"))
            )

            texte_complet += pytesseract.image_to_string(
                image,
                lang="fra+eng"
            ) + "\n"

        pdf.close()

    else:

        image = Image.open(chemin).convert("RGB")

        texte_complet = pytesseract.image_to_string(
            image,
            lang="fra+eng"
        )

    return texte_complet.strip()


# =====================================
# IMPORTATION DES ANALYSES
# =====================================

def show_importation_analyses():

    st.markdown(
        '<p class="main-title">Importation des analyses</p>',
        unsafe_allow_html=True
    )

    st.markdown(
        '<p class="subtitle">'
        'Importer les documents et analyses des patients.'
        '</p>',
        unsafe_allow_html=True
    )

    st.write("")

    # Récupération des rendez-vous
    rendez_vous = get_rendez_vous()

    if rendez_vous is None:

        st.error("Impossible de recuperer les rendez-vous.")
        return

    # =====================================
    # FILTRAGE DES RENDEZ-VOUS PROCHES
    # =====================================

    maintenant = datetime.now()

    limite = maintenant + timedelta(minutes=30)

    rendez_vous_proches = []

    for rdv in rendez_vous:

        try:

            date_heure = datetime.fromisoformat(
                f"{rdv['date_rendez_vous']} "
                f"{rdv['heure_rendez_vous']}"
            )

            if maintenant <= date_heure <= limite:

                rendez_vous_proches.append(rdv)

        except (ValueError, KeyError, TypeError):
            continue

    st.subheader(
        "Patients ayant un rendez-vous dans les 30 prochaines minutes"
    )

    if not rendez_vous_proches:

        st.info(
            "Aucun rendez-vous prevu dans les 30 prochaines minutes."
        )

        return

    # =====================================
    # SELECTION DU PATIENT
    # =====================================

    patients = {}

    for rdv in rendez_vous_proches:

        patient_id = rdv["patient_id"]

        label = (
            f"{rdv['prenom']} {rdv['nom']} "
            f"- {rdv['heure_rendez_vous']} "
            f"(ID: {patient_id})"
        )

        patients[label] = rdv

    st.write("")

    st.subheader("Sélectionner un patient")

    patient_selectionne = st.selectbox(
        "Choisir le patient :",
        list(patients.keys())
    )

    rdv = patients[patient_selectionne]

    st.success("Patient sélectionné")

    st.write(f"**Nom :** {rdv['prenom']} {rdv['nom']}")
    st.write(f"**Téléphone :** {rdv['telephone']}")
    st.write(f"**Date du rendez-vous :** {rdv['date_rendez_vous']}")
    st.write(f"**Heure du rendez-vous :** {rdv['heure_rendez_vous']}")
    st.write(f"**ID patient :** {rdv['patient_id']}")

    st.divider()

    # =====================================
    # IMPORTATION DU DOCUMENT
    # =====================================

    st.subheader("Importer les analyses médicales")

    fichier = st.file_uploader(
        "Sélectionner le document scanné",
        type=["pdf", "png", "jpg", "jpeg"]
    )

    if fichier is not None:

        st.info(f"Document sélectionné : {fichier.name}")

        if st.button(
            "Enregistrer dans le dossier du patient",
            use_container_width=True
        ):

            patient_id = rdv["patient_id"]

            dossier = (
                Path(__file__).resolve().parents[2]
                / "uploads"
                / "analyses"
                / f"patient_{patient_id}"
            )

            dossier.mkdir(
                parents=True,
                exist_ok=True
            )

            extension = Path(fichier.name).suffix.lower()

            nom_fichier = f"{uuid4().hex}{extension}"

            chemin = dossier / nom_fichier

            chemin.write_bytes(fichier.getvalue())

            st.success(
                f"Document enregistré dans le dossier du patient "
                f"{rdv['prenom']} {rdv['nom']}."
            )

            # =====================================
            # EXTRACTION OCR ET RESUME IA
            # =====================================

            try:

                with st.spinner("Extraction du texte en cours..."):

                    texte = extraire_texte(chemin)

                if texte:

                    with st.spinner("Génération du résumé IA en cours..."):

                        succes, resume = run_agent_resume_analyses(texte)

                    if succes:

                        chemin_resume = (
                            dossier / f"resume_ia_{patient_id}.txt"
                        )

                        chemin_resume.write_text(
                            resume,
                            encoding="utf-8"
                        )

                        st.success(
                            "Document enregistré et synthèse IA générée."
                        )

                        if resume.startswith("### Résultats repérés dans le document"):
                            st.warning(
                                "La reformulation IA n'a pas passé le contrôle de fidélité. "
                                "Un relevé conservateur des lignes OCR est affiché; "
                                "le médecin doit vérifier le document original."
                            )
                        else:
                            st.markdown("### Synthèse IA destinée au médecin")
                            st.markdown(resume)

                        st.caption(
                            "Cette synthèse aide à la lecture; elle ne remplace pas "
                            "le compte rendu original ni la vérification du médecin."
                        )

                    else:

                        st.warning(
                            "Document enregistré, mais le résumé IA "
                            "n'a pas pu être généré."
                        )

                else:

                    st.warning(
                        "Aucun texte détecté dans le document."
                    )

            except Exception as erreur:

                st.error(
                    f"Erreur lors du traitement : {erreur}"
                )
