
import requests
import json
from datetime import date, datetime, timedelta

from agent.prompts import (
    SYSTEM_PROMPT,
    TOOL_CALLING_SYSTEM_PROMPT,
    MEDIASSIST_AGENT_SYSTEM_PROMPT
)
from agent.tools import (
    get_available_slots,
    get_tomorrow_appointments,
    update_reminder_status
)
from frontend.services.email_service import envoyer_email


OLLAMA_URL = "http://localhost:11434/api/chat"
MODEL_NAME = "qwen2.5:3b"

# =====================================
# OUTIL DECLARE POUR LE TOOL CALLING
# =====================================

APPOINTMENT_TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "get_available_slots",
            "description": (
                "Consulter le calendrier du cabinet et retourner les créneaux "
                "réellement disponibles entre deux dates."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "date_debut": {
                        "type": "string",
                        "description": "Date de début au format YYYY-MM-DD."
                    },
                    "date_fin": {
                        "type": "string",
                        "description": "Date de fin au format YYYY-MM-DD."
                    }
                },
                "required": ["date_debut", "date_fin"]
            }
        }
    }
]


def _rechercher_avec_tool_calling(message, date_cible, heure_souhaitee=None):
    """Le LLM choisit quand appeler l'outil; Python l'exécute et valide."""
    date_debut_autorisee = max(date_cible, date.today())
    date_limite = date_debut_autorisee + timedelta(days=119)

    messages = [
        {"role": "system", "content": MEDIASSIST_AGENT_SYSTEM_PROMPT + "\\n\\n" + TOOL_CALLING_SYSTEM_PROMPT},
        {
            "role": "user",
            "content": (
                f"Demande : {message}\n"
                f"Date cible : {date_cible.isoformat()}\n"
                f"Heure souhaitée : {heure_souhaitee or 'Non précisée'}\n"
                f"Aujourd'hui : {date.today().isoformat()}\n"
                f"Début autorisé : {date_debut_autorisee.isoformat()}\n"
                f"Fin maximale : {date_limite.isoformat()}\n"
                "Consulte le calendrier avec l'outil avant de répondre."
            )
        }
    ]

    slots_trouves = {}
    plages_recherchees = set()
    derniere_date_recherchee = None
    nombre_appels = 0
    max_appels = 6

    for _ in range(max_appels):
        try:
            response = requests.post(
                OLLAMA_URL,
                json={
                    "model": MODEL_NAME,
                    "messages": messages,
                    "tools": APPOINTMENT_TOOLS,
                    "stream": False,
                    "options": {"temperature": 0.1}
                },
                timeout=180
            )
            response.raise_for_status()
            assistant_message = response.json()["message"]
        except requests.RequestException as e:
            return {"message": f"Erreur Ollama : {e}", "slots": []}
        except (KeyError, ValueError) as e:
            return {"message": f"Réponse Ollama invalide : {e}", "slots": []}

        tool_calls = assistant_message.get("tool_calls") or []
        if not tool_calls:
            break

        messages.append(assistant_message)

        for tool_call in tool_calls:
            function = tool_call.get("function", {})
            tool_name = function.get("name")
            arguments = function.get("arguments", {})

            if tool_name != "get_available_slots":
                messages.append({
                    "role": "tool",
                    "tool_name": str(tool_name),
                    "content": "Outil inconnu. Utilise get_available_slots."
                })
                continue

            if isinstance(arguments, str):
                try:
                    arguments = json.loads(arguments)
                except json.JSONDecodeError:
                    arguments = {}

            try:
                debut = date.fromisoformat(arguments["date_debut"])
                fin = date.fromisoformat(arguments["date_fin"])
            except (KeyError, TypeError, ValueError):
                messages.append({
                    "role": "tool",
                    "tool_name": tool_name,
                    "content": (
                        "Dates invalides. Fournis date_debut et date_fin "
                        "au format YYYY-MM-DD."
                    )
                })
                continue

            # Le LLM ne peut pas dépasser la fenêtre autorisée.
            if (
                fin < debut
                or debut < date_debut_autorisee
                or fin > date_limite
                or (fin - debut).days > 119
            ):
                messages.append({
                    "role": "tool",
                    "tool_name": tool_name,
                    "content": (
                        "Plage refusée. Recherche entre "
                        f"{date_debut_autorisee.isoformat()} et "
                        f"{date_limite.isoformat()} uniquement."
                    )
                })
                continue

            plage = (debut.isoformat(), fin.isoformat())
            if plage in plages_recherchees:
                messages.append({
                    "role": "tool",
                    "tool_name": tool_name,
                    "content": "Cette période a déjà été recherchée. Élargis ou termine."
                })
                continue

            plages_recherchees.add(plage)
            derniere_date_recherchee = max(fin, derniere_date_recherchee or fin)

            resultat = get_available_slots(debut.isoformat(), fin.isoformat())

            if isinstance(resultat, dict) and "error" in resultat:
                return {"message": resultat["error"], "slots": []}

            if not isinstance(resultat, list):
                return {
                    "message": "Format inattendu retourné par le calendrier.",
                    "slots": []
                }

            for slot in resultat:
                if isinstance(slot, dict) and slot.get("date") and slot.get("heure"):
                    slots_trouves[(slot["date"], slot["heure"])] = slot

            nombre_appels += 1
            messages.append({
                "role": "tool",
                "tool_name": tool_name,
                "content": json.dumps(resultat, ensure_ascii=False)
            })

            if nombre_appels >= max_appels:
                break

        if nombre_appels >= max_appels:
            break

    if not slots_trouves:
        if derniere_date_recherchee and derniere_date_recherchee >= date_limite:
            return {
                "message": "Aucun créneau disponible dans les 120 jours de recherche.",
                "slots": []
            }
        if not plages_recherchees:
            return {
                "message": (
                    "L'agent n'a pas lancé la recherche des disponibilités. "
                    "Veuillez réessayer."
                ),
                "slots": []
            }
        return {
            "message": (
                "Aucun créneau trouvé dans les périodes consultées. "
                "L'agent n'a pas terminé toute la période de recherche."
            ),
            "slots": []
        }

    # Le classement garantit que seuls les créneaux réels sont proposés.
    if heure_souhaitee:
        heure_cible = datetime.strptime(heure_souhaitee, "%H:%M").time()
        cible = datetime.combine(date_cible, heure_cible)

        slots_tries = sorted(
            slots_trouves.values(),
            key=lambda slot: abs(
                (
                    datetime.combine(
                        date.fromisoformat(slot["date"]),
                        datetime.strptime(slot["heure"], "%H:%M").time()
                    ) - cible
                ).total_seconds()
            )
        )

        exact = any(
            slot["date"] == date_cible.isoformat()
            and slot["heure"] == heure_souhaitee
            for slot in slots_tries
        )
        meme_jour = any(
            slot["date"] == date_cible.isoformat()
            for slot in slots_tries
        )

        if exact:
            texte = "Le créneau demandé est disponible."
        elif meme_jour:
            texte = (
                "Le créneau demandé est indisponible. "
                "Voici les horaires les plus proches le même jour."
            )
        else:
            texte = (
                "Voici les prochaines disponibilités les plus proches "
                "de la date et de l'heure demandées."
            )
    else:
        slots_tries = sorted(
            slots_trouves.values(),
            key=lambda slot: (
                abs((date.fromisoformat(slot["date"]) - date_cible).days),
                slot["date"],
                slot["heure"]
            )
        )
        texte = (
            "Voici les créneaux disponibles les plus proches "
            "de la date de contrôle prévue."
        )

    return preparer_resultat(texte, slots_tries[:5])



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
    try:
        date_demandee = date.fromisoformat(date_debut)
        datetime.strptime(heure_souhaitee, "%H:%M")
    except (TypeError, ValueError):
        return {
            "message": "La date ou l'heure demandée est invalide.",
            "slots": []
        }

    if date_demandee < date.today():
        return {
            "message": "La date demandée ne peut pas être dans le passé.",
            "slots": []
        }

    return _rechercher_avec_tool_calling(
        message,
        date_demandee,
        heure_souhaitee
    )

# =====================================
# RECHERCHE DES CRENEAUX DE CONTROLE
# =====================================

def run_agent_controle(message, date_controle_prevue):
    try:
        date_cible = date.fromisoformat(date_controle_prevue)
    except (TypeError, ValueError):
        return {
            "message": "La date du contrôle est invalide.",
            "slots": []
        }

    return _rechercher_avec_tool_calling(message, date_cible)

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


