
from agent.tools import get_tomorrow_appointments
from frontend.services.email_service import envoyer_email

rendez_vous = get_tomorrow_appointments()

if isinstance(rendez_vous, dict) and "error" in rendez_vous:
    print(rendez_vous["error"])

elif not rendez_vous:
    print("Aucun rendez-vous demain.")

else:
    for rdv in rendez_vous:

        email_patient = rdv.get("email")

        if email_patient:
            resultat, message = envoyer_email(
                email_patient,
                "Rappel de rendez-vous - MediAssist",
                f"""
Bonjour {rdv['prenom']} {rdv['nom']},

Nous vous rappelons votre rendez-vous prévu le
{rdv['date_rendez_vous']} à {rdv['heure_rendez_vous']}.

Cordialement,
Secrétariat médical MediAssist
"""
            )

            print("Patient :", rdv["prenom"], rdv["nom"])
            print("Destinataire :", email_patient)
            print("Résultat :", resultat)
            print("Message :", message)

        else:
            print("Patient sans email :", rdv["prenom"], rdv["nom"])
