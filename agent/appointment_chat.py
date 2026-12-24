"""Agent conversationnel de prise de rendez-vous MediAssist.

Le LLM comprend les messages et choisit les outils. Les règles métier,
la validation des données et l'enregistrement restent exécutés par Python.
"""

import json
from datetime import date, datetime, timedelta

import requests

from agent.tools import get_available_slots, find_patient_by_phone

OLLAMA_URL = "http://localhost:11434/api/chat"
MODEL_NAME = "qwen2.5:3b"

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "consulter_disponibilites",
            "description": "Consulter le vrai calendrier après avoir compris la date souhaitée.",
            "parameters": {
                "type": "object",
                "properties": {
                    "date_debut": {"type": "string", "description": "Date YYYY-MM-DD"},
                    "heure_souhaitee": {"type": "string", "description": "Heure HH:MM ou chaîne vide si inconnue"}
                },
                "required": ["date_debut", "heure_souhaitee"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "selectionner_creneau",
            "description": "Sélectionner un créneau à partir de son numéro dans la liste proposée par MediAssist.",
            "parameters": {
                "type": "object",
                "properties": {"numero": {"type": "integer", "description": "Numéro affiché, à partir de 1"}},
                "required": ["numero"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "rechercher_patient_par_telephone",
            "description": "Rechercher un patient existant à partir du téléphone communiqué.",
            "parameters": {
                "type": "object",
                "properties": {"telephone": {"type": "string"}},
                "required": ["telephone"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "confirmer_identite_patient",
            "description": "Marquer que la secrétaire a confirmé l’identité du patient existant affiché.",
            "parameters": {"type": "object", "properties": {"confirmation": {"type": "boolean"}}, "required": ["confirmation"]}
        }
    },
    {
        "type": "function",
        "function": {
            "name": "preparer_nouveau_patient",
            "description": "Préparer les coordonnées d'un nouveau patient sans les enregistrer.",
            "parameters": {
                "type": "object",
                "properties": {
                    "nom": {"type": "string"},
                    "prenom": {"type": "string"},
                    "telephone": {"type": "string"},
                    "email": {"type": "string"}
                },
                "required": ["nom", "prenom", "telephone", "email"]
            }
        }
    }
]

SYSTEM_PROMPT = """
Tu es MediAssist, l'assistant conversationnel du secrétariat médical.
Tu échanges naturellement en français ou en darija tunisienne selon la langue
de la secrétaire. Tu es chaleureux, bref, professionnel et tu ne fais pas
remplir de formulaire.

OBJECTIF : préparer un rendez-vous en conversation.
1. Comprends la date et éventuellement l'heure voulues. Si elles sont connues,
   appelle consulter_disponibilites. N'invente jamais une disponibilité.
2. Présente les créneaux retournés avec des numéros. Si le créneau demandé
   est libre, indique-le et propose aussi quelques horaires voisins.
   Sinon propose les horaires les plus proches.
3. Quand la secrétaire répond "le 2", "numéro 2" ou donne la date/heure d'un
   créneau affiché, appelle selectionner_creneau avec le bon numéro.
4. Ensuite demande le téléphone du patient. Quand il est fourni, appelle
   rechercher_patient_par_telephone.
5. Si le patient existe, utilise uniquement les données retournées et demande
   confirmation de son identité. S'il n'existe pas, demande son nom et prénom,
   puis appelle preparer_nouveau_patient. L'email est facultatif.
6. Quand le créneau et le patient sont prêts, indique qu'un récapitulatif
   attend la confirmation dans l'interface. Ne dis pas que le rendez-vous est
   enregistré.
7. Si une information manque, pose une seule question à la fois.

DATE DU JOUR : {today}

ETAT ACTUEL :
{state}

REGLES :
- Le calendrier et les outils Python sont la seule source de vérité.
- Ne crée jamais de patient ni de rendez-vous toi-même.
- Aucun enregistrement avant le clic explicite sur le bouton de confirmation.
- N'invente pas de nom, téléphone, email, date ou heure.
- Si la secrétaire corrige une information, tiens compte de la correction.
- Ne révèle pas de données de patients autres que le patient recherché.
"""

def initial_state():
    return {
        "slots": [],
        "selected_slot": None,
        "patient": None,
        "new_patient": None,
        "ready_to_confirm": False,
    }


def _normaliser_arguments(arguments):
    if isinstance(arguments, str):
        try:
            arguments = json.loads(arguments)
        except json.JSONDecodeError:
            return {}
    return arguments if isinstance(arguments, dict) else {}


def _executer_outil(name, args, state):
    if name == "consulter_disponibilites":
        try:
            target = date.fromisoformat(args.get("date_debut", ""))
        except (TypeError, ValueError):
            return {"error": "Date invalide. Demande une date claire à la secrétaire."}

        if target < date.today():
            return {"error": "La date demandée est passée."}
        if target > date.today() + timedelta(days=119):
            return {"error": "La recherche est limitée aux 120 prochains jours."}

        heure = (args.get("heure_souhaitee") or "").strip()
        if heure:
            try:
                target_dt = datetime.combine(target, datetime.strptime(heure, "%H:%M").time())
            except ValueError:
                return {"error": "Heure invalide. Format attendu HH:MM."}
        else:
            target_dt = datetime.combine(target, datetime.min.time())

        fin = min(target + timedelta(days=119), date.today() + timedelta(days=119))
        resultat = get_available_slots(target.isoformat(), fin.isoformat())
        if isinstance(resultat, dict) and resultat.get("error"):
            return resultat
        if not isinstance(resultat, list):
            return {"error": "Réponse inattendue du calendrier."}

        def distance(slot):
            try:
                slot_dt = datetime.combine(
                    date.fromisoformat(slot["date"]),
                    datetime.strptime(slot["heure"], "%H:%M").time()
                )
                return abs((slot_dt - target_dt).total_seconds())
            except (KeyError, TypeError, ValueError):
                return float("inf")

        slots = sorted(
            [s for s in resultat if isinstance(s, dict) and s.get("date") and s.get("heure")],
            key=distance
        )[:5]

        state["slots"] = slots
        state["selected_slot"] = None
        state["patient"] = None
        state["new_patient"] = None
        state["ready_to_confirm"] = False
        return {"requested_date": target.isoformat(), "requested_time": heure or None, "available_slots": slots}

    if name == "selectionner_creneau":
        try:
            numero = int(args.get("numero", 0))
        except (TypeError, ValueError):
            numero = 0
        if numero < 1 or numero > len(state.get("slots", [])):
            return {"error": "Numéro de créneau invalide. Rappelle les choix disponibles."}
        state["selected_slot"] = state["slots"][numero - 1]
        state["ready_to_confirm"] = False
        return {"selected_slot": state["selected_slot"], "next_step": "Demander le téléphone du patient."}

    if name == "rechercher_patient_par_telephone":
        if not state.get("selected_slot"):
            return {"error": "Choisis d'abord un créneau disponible."}
        telephone = str(args.get("telephone", "")).strip()
        if len(telephone) < 6:
            return {"error": "Numéro de téléphone incomplet."}
        patient = find_patient_by_phone(telephone)
        if patient is None or (isinstance(patient, dict) and patient.get("error")):
            state["patient"] = None
            state["new_patient"] = None
            state["ready_to_confirm"] = False
            return {"found": False, "message": "Aucun patient avec ce numéro. Demander nom et prénom; email facultatif."}
        if not isinstance(patient, dict):
            return {"error": "Impossible de vérifier le patient pour le moment."}
        state["patient"] = patient
        state["new_patient"] = None
        state["ready_to_confirm"] = False
        return {"found": True, "patient": {k: patient.get(k) for k in ("id", "nom", "prenom", "telephone", "email")}}

    if name == "confirmer_identite_patient":
        if not state.get("selected_slot"):
            return {"error": "Sélectionne d'abord un créneau disponible."}
        if not state.get("patient") or args.get("confirmation") is not True:
            return {"error": "Identité non confirmée."}
        state["ready_to_confirm"] = True
        return {"confirmed": True, "message": "Identité confirmée. Le récapitulatif peut être présenté."}

    if name == "preparer_nouveau_patient":
        if not state.get("selected_slot"):
            return {"error": "Sélectionne d'abord un créneau disponible."}
        nom = str(args.get("nom", "")).strip()
        prenom = str(args.get("prenom", "")).strip()
        telephone = str(args.get("telephone", "")).strip()
        email = str(args.get("email", "")).strip()
        if not nom or not prenom or len(telephone) < 6:
            return {"error": "Nom, prénom et téléphone sont obligatoires. Email facultatif."}
        state["new_patient"] = {
            "nom": nom, "prenom": prenom, "telephone": telephone,
            "email": email or None
        }
        state["patient"] = None
        state["ready_to_confirm"] = True
        return {"prepared": True, "message": "Nouveau patient préparé en mémoire uniquement; aucun enregistrement effectué."}

    return {"error": "Outil inconnu."}


def process_appointment_message(user_message, state, history):
    """Laisser Qwen choisir les outils, puis exécuter les règles métier en Python."""
    if not isinstance(state, dict):
        state = initial_state()

    safe_history = [
        {"role": item["role"], "content": item["content"]}
        for item in (history or [])[-12:]
        if item.get("role") in ("user", "assistant") and isinstance(item.get("content"), str)
    ]

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT.format(
            today=date.today().isoformat(),
            state=json.dumps(state, ensure_ascii=False)
        )}
    ] + safe_history + [{"role": "user", "content": user_message}]

    try:
        for _ in range(5):
            response = requests.post(
                OLLAMA_URL,
                json={
                    "model": MODEL_NAME,
                    "messages": messages,
                    "tools": TOOLS,
                    "stream": False,
                    "options": {"temperature": 0.1}
                },
                timeout=180
            )
            response.raise_for_status()
            assistant_message = response.json()["message"]
            calls = assistant_message.get("tool_calls") or []
            if not calls:
                return assistant_message.get("content", "").strip() or "Peux-tu préciser ta demande ?", state

            messages.append(assistant_message)
            for call in calls:
                function = call.get("function", {})
                name = function.get("name")
                args = _normaliser_arguments(function.get("arguments", {}))
                result = _executer_outil(name, args, state)
                messages.append({
                    "role": "tool",
                    "tool_name": name or "unknown",
                    "content": json.dumps(result, ensure_ascii=False)
                })

        return "J'ai consulté les informations disponibles. Peux-tu me préciser la prochaine étape ?", state

    except requests.RequestException as exc:
        return f"Je n'arrive pas à joindre Ollama pour le moment : {exc}", state
    except (KeyError, ValueError, TypeError) as exc:
        return f"La réponse de l'agent est invalide : {exc}", state


def confirmer_rendez_vous(state):
    """Appelé uniquement par le bouton de confirmation Streamlit."""
    if not state.get("selected_slot"):
        return {"error": "Aucun créneau sélectionné."}
    if not state.get("patient") and not state.get("new_patient"):
        return {"error": "Les informations du patient sont incomplètes."}

    from agent.tools import create_chat_appointment

    slot = state["selected_slot"]
    patient = state.get("patient") or {}
    nouveau = state.get("new_patient") or {}
    payload = {
        "patient_id": patient.get("id"),
        "nom": nouveau.get("nom"),
        "prenom": nouveau.get("prenom"),
        "telephone": patient.get("telephone") or nouveau.get("telephone"),
        "email": patient.get("email") or nouveau.get("email"),
        "date_rendez_vous": slot["date"],
        "heure_rendez_vous": slot["heure"],
    }
    return create_chat_appointment(payload)
