
import os
import smtplib
from email.message import EmailMessage
from dotenv import load_dotenv

load_dotenv()


def envoyer_email(destinataire, sujet, contenu):

    email_expediteur = os.getenv("EMAIL_ADDRESS")
    mot_de_passe = os.getenv("EMAIL_PASSWORD")

    if not email_expediteur or not mot_de_passe:
        return False, "Configuration Gmail manquante."

    message = EmailMessage()
    message["From"] = email_expediteur
    message["To"] = destinataire
    message["Subject"] = sujet
    message.set_content(contenu)

    try:
        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as serveur:
            serveur.login(email_expediteur, mot_de_passe)
            serveur.send_message(message)

        return True, "Email envoyé avec succès."

    except Exception as e:
        return False, str(e)
