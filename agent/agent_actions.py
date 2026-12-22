"""Outils d'orchestration du MediAssist Agent.

Les outils sont exécutés par Python après un Tool Call généré par Qwen.
Les actions sensibles, comme l'envoi d'un email, restent protégées
par une confirmation explicite de la secrétaire dans l'interface.
"""

import json
import requests

from agent.prompts import (
    SUMMARY_TOOL_CALLING_PROMPT,
    EMAIL_TOOL_CALLING_PROMPT,
    MEDIASSIST_AGENT_SYSTEM_PROMPT
)

OLLAMA_URL = "http://localhost:11434/api/chat"
MODEL_NAME = "qwen2.5:3b"


SUMMARY_TOOL = [
    {
        "type": "function",
        "function": {
            "name": "generer_resume_analyses",
            "description": (
                "Déléguer à la fonction spécialisée la génération d'un résumé "
                "fidèle du document médical déjà extrait par OCR."
            ),
            "parameters": {
                "type": "object",
                "properties": {},
                "required": []
            }
        }
    }
]


EMAIL_TOOL = [
    {
        "type": "function",
        "function": {
            "name": "envoyer_rappel_patient",
            "description": (
                "Envoyer le rappel email du rendez-vous correspondant "
                "à l'identifiant fourni, après confirmation de la secrétaire."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "appointment_id": {
                        "type": "integer",
                        "description": "Identifiant exact du rendez-vous."
                    }
                },
                "required": ["appointment_id"]
            }
        }
    }
]


def _demander_tool_call(system_prompt, user_message, tools, nom_outil_attendu):
    """Demander à Qwen de sélectionner l'outil adapté à la tâche courante."""

    try:
        response = requests.post(
            OLLAMA_URL,
            json={
                "model": MODEL_NAME,
                "messages": [
                    {"role": "system", "content": MEDIASSIST_AGENT_SYSTEM_PROMPT + "\\n\\n" + system_prompt},
                    {"role": "user", "content": user_message}
                ],
                "tools": tools,
                "stream": False,
                "options": {"temperature": 0.1}
            },
            timeout=180
        )
        response.raise_for_status()
        assistant_message = response.json()["message"]

    except requests.RequestException as erreur:
        return False, f"Erreur Ollama : {erreur}"

    except (KeyError, ValueError) as erreur:
        return False, f"Réponse Ollama invalide : {erreur}"

    tool_calls = assistant_message.get("tool_calls") or []

    for tool_call in tool_calls:
        function = tool_call.get("function", {})
        nom_outil = function.get("name")

        if nom_outil != nom_outil_attendu:
            continue

        arguments = function.get("arguments", {})

        if isinstance(arguments, str):
            try:
                arguments = json.loads(arguments)
            except json.JSONDecodeError:
                return False, "Arguments du Tool Call invalides."

        if not isinstance(arguments, dict):
            return False, "Format des arguments du Tool Call invalide."

        return True, arguments

    return False, (
        "L'agent n'a pas demandé l'outil attendu. "
        "Aucune action n'a été exécutée."
    )


def run_agent_resume_analyses(texte_ocr):
    """L'agent délègue le résumé à l'outil spécialisé, puis retourne son résultat."""

    if not isinstance(texte_ocr, str) or not texte_ocr.strip():
        return False, "Aucun texte extrait du document."

    succes, arguments = _demander_tool_call(
        SUMMARY_TOOL_CALLING_PROMPT,
        (
            "Le document médical a été extrait par OCR. "
            "La secrétaire demande la génération du résumé. "
            "Appelle l'outil generer_resume_analyses."
        ),
        SUMMARY_TOOL,
        "generer_resume_analyses"
    )

    if not succes:
        return False, arguments

    # Le texte OCR reste côté Python et n'est pas retranscrit par le LLM
    # dans les arguments du Tool Call.
    from agent.agent import generer_resume_analyses

    return generer_resume_analyses(texte_ocr)


def run_agent_envoyer_rappel_patient(
    appointment_id,
    confirmation_secretaire=False
):
    """L'agent demande l'outil d'envoi, uniquement après confirmation UI."""

    if not confirmation_secretaire:
        return False, (
            "Envoi refusé : une confirmation explicite de la secrétaire "
            "est obligatoire."
        )

    try:
        identifiant_attendu = int(appointment_id)
    except (TypeError, ValueError):
        return False, "Identifiant de rendez-vous invalide."

    succes, arguments = _demander_tool_call(
        EMAIL_TOOL_CALLING_PROMPT,
        (
            "La secrétaire a explicitement confirmé l'envoi du rappel. "
            f"L'identifiant autorisé est {identifiant_attendu}. "
            "Appelle envoyer_rappel_patient avec cet identifiant exact."
        ),
        EMAIL_TOOL,
        "envoyer_rappel_patient"
    )

    if not succes:
        return False, arguments

    try:
        identifiant_tool = int(arguments["appointment_id"])
    except (KeyError, TypeError, ValueError):
        return False, "L'identifiant fourni par le Tool Call est invalide."

    # Ne jamais laisser le LLM choisir un autre rendez-vous.
    if identifiant_tool != identifiant_attendu:
        return False, (
            "Envoi refusé : l'identifiant du Tool Call ne correspond pas "
            "au rendez-vous confirmé dans l'interface."
        )

    from agent.agent import envoyer_rappel_patient

    return envoyer_rappel_patient(identifiant_attendu)
