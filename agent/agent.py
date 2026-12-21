
import requests
from datetime import date, datetime, timedelta

from agent.prompts import SYSTEM_PROMPT
from agent.tools import (
    get_available_slots,
    get_tomorrow_appointments,
    update_reminder_status
)
from frontend.services.email_service import envoyer_email


OLLAMA_URL = "http://localhost:11434/api/chat"
MODEL_NAME = "qwen2.5:3b"


# =====================================
# GENERATION DES REPONSES AVEC QWEN
# =====================================

def ask_qwen(message, available_slots, system_prompt=SYSTEM_PROMPT):

    context = f"""
    Demande :
    {message}

    Créneaux réellement disponibles :
    {available_slots}

    Présente clairement le résultat.
    Ne propose que les créneaux fournis.
    Ne jamais inventer une date ou une heure.
    Réponds en français simple.
    """

    try:
        response = requests.post(
            OLLAMA_URL,
            json={
                "model": MODEL_NAME,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": context}
                ],
                "stream": False
            },
            timeout=120
        )

        response.raise_for_status()
        return response.json()["message"]["content"]

    except requests.RequestException as e:
        return f"Erreur Ollama : {e}"


# =====================================
# PREPARER LE RESULTAT
# =====================================

def preparer_resultat(message, slots):

    texte = ask_qwen(message, slots)

    return {
        "message": texte,
        "slots": slots
    }


# =====================================
# RECHERCHE DES RENDEZ-VOUS
# =====================================

def run_agent(message, date_debut, heure_souhaitee):

    date_demandee = date.fromisoformat(date_debut)
    limite = date_demandee + timedelta(days=119)

    def rechercher(debut, fin):

        if debut > limite:
            return []

        return get_available_slots(
            debut.isoformat(),
            min(fin, limite).isoformat()
        )

    # 1. Vérifier la date demandée
    slots = rechercher(date_demandee, date_demandee)

    if isinstance(slots, dict) and "error" in slots:
        return {
            "message": slots["error"],
            "slots": []
        }

    # 2. Vérifier le créneau exact
    exact = [
        slot for slot in slots
        if slot["date"] == date_debut
        and slot["heure"] == heure_souhaitee
    ]

    if exact:
        return preparer_resultat(
            "Le créneau demandé est disponible.",
            exact
        )

    # 3. Chercher les horaires les plus proches le même jour
    if slots:

        slots.sort(
            key=lambda slot: abs(
                (
                    datetime.strptime(slot["heure"], "%H:%M")
                    - datetime.strptime(heure_souhaitee, "%H:%M")
                ).total_seconds()
            )
        )

        return preparer_resultat(
            "Le créneau demandé est indisponible. "
            "Voici les horaires les plus proches le même jour.",
            slots[:5]
        )

    # 4. Chercher dans les 7 prochains jours
    fin_semaine = min(
        date_demandee + timedelta(days=6),
        limite
    )

    slots = rechercher(
        date_demandee + timedelta(days=1),
        fin_semaine
    )

    if isinstance(slots, dict) and "error" in slots:
        return {"message": slots["error"], "slots": []}

    if slots:
        return preparer_resultat(
            "Aucun créneau disponible le jour demandé. "
            "Voici les prochaines disponibilités de la semaine.",
            slots[:5]
        )

    # 5. Chercher jusqu'à la fin du mois
    if date_demandee.month == 12:
        fin_mois = date(
            date_demandee.year + 1, 1, 1
        ) - timedelta(days=1)
    else:
        fin_mois = date(
            date_demandee.year,
            date_demandee.month + 1,
            1
        ) - timedelta(days=1)

    if fin_mois > fin_semaine:

        slots = rechercher(
            fin_semaine + timedelta(days=1),
            fin_mois
        )

        if isinstance(slots, dict) and "error" in slots:
            return {"message": slots["error"], "slots": []}

        if slots:
            return preparer_resultat(
                "Aucune disponibilité cette semaine. "
                "Voici les prochaines disponibilités du mois.",
                slots[:5]
            )

    # 6. Chercher dans les mois suivants
    debut_suivant = max(
        fin_mois + timedelta(days=1),
        date_demandee + timedelta(days=1)
    )

    if debut_suivant <= limite:

        slots = rechercher(debut_suivant, limite)

        if isinstance(slots, dict) and "error" in slots:
            return {"message": slots["error"], "slots": []}

        if slots:
            return preparer_resultat(
                "Aucune disponibilité dans le mois demandé. "
                "Voici les prochaines disponibilités.",
                slots[:5]
            )

    return {
        "message": "Aucun rendez-vous disponible dans les 120 prochains jours.",
        "slots": []
    }


# =====================================
# RECHERCHE DES CRENEAUX DE CONTROLE
# =====================================

def run_agent_controle(message, date_controle_prevue):

    try:
        date_cible = date.fromisoformat(date_controle_prevue)
    except ValueError:
        return {
            "message": "La date du contrôle est invalide.",
            "slots": []
        }

    # Ne pas rechercher dans le passé
    date_debut = max(date_cible, date.today())

    # Recherche sur une période de 120 jours
    date_fin = date_debut + timedelta(days=119)

    slots = get_available_slots(
        date_debut.isoformat(),
        date_fin.isoformat()
    )

    if isinstance(slots, dict) and "error" in slots:
        return {
            "message": slots["error"],
            "slots": []
        }

    if not slots:
        return {
            "message": "Aucun créneau disponible pour ce contrôle dans les 120 prochains jours.",
            "slots": []
        }

    # Trier les créneaux selon leur proximité avec la date prévue
    slots.sort(
        key=lambda slot: (
            abs(
                (
                    date.fromisoformat(slot["date"]) - date_cible
                ).days
            ),
            slot["date"],
            slot["heure"]
        )
    )

    meilleurs_slots = slots[:5]

    return preparer_resultat(
        message + "\nDate de contrôle souhaitée : "
        + date_cible.strftime("%d/%m/%Y")
        + ". Présente les créneaux les plus proches.",
        meilleurs_slots
    )


# =====================================
# RAPPELS DES RENDEZ-VOUS DE DEMAIN
# =====================================

def preparer_rappels_demain(mode_test=True):

    rendez_vous = get_tomorrow_appointments()

    if isinstance(rendez_vous, dict) and "error" in rendez_vous:
        return {
            "message": rendez_vous["error"],
            "emails": [],
            "appels": []
        }

    if not rendez_vous:
        return {
            "message": "Aucun rendez-vous prévu pour demain.",
            "emails": [],
            "appels": []
        }

    emails = []
    appels = []

    for rdv in rendez_vous:

        appointment_id = rdv["appointment_id"]

        # Ne pas renvoyer un rappel déjà envoyé
        if rdv.get("statut_rappel") == "Envoye":
            continue

        # Patient sans email
        if not rdv.get("email"):

            if mode_test:
                appels.append({
                    **rdv,
                    "statut_rappel": "Test - Sans email"
                })
                continue

            resultat = update_reminder_status(
                appointment_id,
                "Sans email"
            )

            if isinstance(resultat, dict) and "error" in resultat:
                appels.append({
                    **rdv,
                    "statut_rappel": "Erreur",
                    "message_envoi": resultat["error"]
                })
                continue

            appels.append({
                **rdv,
                "statut_rappel": "Sans email"
            })

            continue

        # Préparer un message fixe
        date_rdv = datetime.strptime(
            rdv["date_rendez_vous"],
            "%Y-%m-%d"
        ).strftime("%d/%m/%Y")

        heure_rdv = rdv["heure_rendez_vous"]

        message = f"""Bonjour {rdv['prenom']},

Nous vous rappelons que votre rendez-vous médical chez MediAssist est prévu comme suit :

Date : {date_rdv}
Heure : {heure_rdv}

Nous vous remercions de votre présence.

Cordialement,
L'équipe MediAssist."""

        # MODE TEST : aucun email envoyé
        if mode_test:
            emails.append({
                **rdv,
                "message_rappel": message,
                "statut_rappel": "Test - Non envoyé"
            })
            continue

        # MODE REEL : envoyer l'email
        succes, resultat_envoi = envoyer_email(
            rdv["email"],
            "Rappel de rendez-vous - MediAssist",
            message
        )

        if succes:

            resultat = update_reminder_status(
                appointment_id,
                "Envoye"
            )

            if isinstance(resultat, dict) and "error" in resultat:
                emails.append({
                    **rdv,
                    "statut_rappel": "Erreur",
                    "message_envoi": (
                        "Email envoyé, mais erreur "
                        "d'enregistrement : " + resultat["error"]
                    )
                })
                continue

            emails.append({
                **rdv,
                "message_rappel": message,
                "statut_rappel": "Envoye",
                "message_envoi": resultat_envoi
            })

        else:

            update_reminder_status(
                appointment_id,
                "Erreur",
                resultat_envoi
            )

            emails.append({
                **rdv,
                "statut_rappel": "Erreur",
                "message_envoi": resultat_envoi
            })

    return {
        "message": (
            "Mode test terminé : aucun email envoyé."
            if mode_test
            else "Traitement des rappels terminé."
        ),
        "emails": emails,
        "appels": appels
    }

# =====================================
# ENVOYER UN RAPPEL POUR UN SEUL PATIENT
# =====================================

def envoyer_rappel_patient(appointment_id):

    rendez_vous = get_tomorrow_appointments()

    if isinstance(rendez_vous, dict) and "error" in rendez_vous:
        return False, rendez_vous["error"]

    rdv = next(
        (
            r for r in rendez_vous
            if r["appointment_id"] == appointment_id
        ),
        None
    )

    if rdv is None:
        return False, "Rendez-vous de demain introuvable."

    if rdv.get("statut_rappel") == "Envoye":
        return False, "Ce rappel a déjà été envoyé."

    if not rdv.get("email"):
        return False, "Ce patient ne possède pas d'adresse email."

    date_rdv = datetime.strptime(
        rdv["date_rendez_vous"],
        "%Y-%m-%d"
    ).strftime("%d/%m/%Y")

    message = f"""Bonjour {rdv['prenom']},

        Nous vous rappelons que votre rendez-vous médical chez MediAssist est prévu comme suit :

        Date : {date_rdv}
        Heure : {rdv['heure_rendez_vous']}

        Nous vous remercions de votre présence.

        Cordialement,
        L'équipe MediAssist."""

    succes, resultat = envoyer_email(
        rdv["email"],
        "Rappel de rendez-vous - MediAssist",
        message
    )

    if not succes:
        update_reminder_status(
            appointment_id,
            "Erreur",
            resultat
        )
        return False, resultat

    statut = update_reminder_status(
        appointment_id,
        "Envoye"
    )

    if isinstance(statut, dict) and "error" in statut:
        return False, (
            "Email envoyé, mais erreur d'enregistrement : "
            + statut["error"]
        )

    return True, "Rappel envoyé avec succès."



# =====================================
# RESUME IA DES ANALYSES MEDICALES
# =====================================

def generer_resume_analyses(texte_ocr):

    if not texte_ocr.strip():
        return False, "Aucun texte extrait du document."

   
    system_prompt_medical = """
    Tu es un assistant de synthèse de documents médicaux
    destiné à aider le médecin à lire les analyses du patient.

    OBJECTIF :
    Présenter clairement et simplement les informations
    réellement présentes dans le document fourni.

    REGLES OBLIGATOIRES :
    - Utilise uniquement les informations du document.
    - N'invente aucune donnée, valeur, date ou information.
    - Ne suppose jamais que le document est fictif.
    - Ne donne aucun diagnostic.
    - Ne propose aucun traitement ni prescription.
    - Ne donne aucune recommandation médicale.
    - Ne répète pas des informations générales inutiles.
    - Ne crée pas de points à vérifier s'ils ne sont pas
      réellement justifiés par le contenu du document.
    - Conserve exactement les noms des analyses, les résultats,
      les unités et les valeurs de référence.
    - Ne modifie jamais les valeurs numériques.
    - Si une information est illisible, indique-le clairement.
    - Si une information n'existe pas dans le document,
      ne l'invente pas et ne crée pas une rubrique inutile.

    FORMAT DU RESUME :

    1. Résumé des analyses :
       Présente les analyses et leurs résultats.

    2. Valeurs de référence :
       Présente les valeurs de référence lorsqu'elles existent.

    3. Observations sur les résultats :
       Indique uniquement si une valeur est supérieure,
       inférieure ou dans l'intervalle de référence fourni.
       Ne transforme pas cette comparaison en diagnostic.

    4. Informations illisibles :
       Mentionne uniquement les éléments réellement illisibles,
       si nécessaire.

    STYLE :
    - Français simple, clair et professionnel.
    - Réponses courtes et directes.
    - Utilise des listes pour faciliter la lecture.
    - Pas de longues introductions.
    - Pas de conclusion répétitive.

    Termine par :
    "Le médecin doit vérifier ce résumé avec le document original."
    """


    try:
        response = requests.post(
            OLLAMA_URL,
            json={
                "model": MODEL_NAME,
                "messages": [
                    {
                        "role": "system",
                        "content": system_prompt_medical
                    },
                    {
                        "role": "user",
                        "content": texte_ocr
                    }
                ],
                "stream": False,
                "options": {
                    "temperature": 0.1
                }
            },
            timeout=180
        )

        response.raise_for_status()

        resume = response.json()["message"]["content"]

        return True, resume.strip()

    except requests.RequestException as e:
        return False, f"Erreur Ollama : {e}"
    except (KeyError, ValueError) as e:
        return False, f"Erreur de réponse IA : {e}"


