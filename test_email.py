
from frontend.services.email_service import envoyer_email

resultat, message = envoyer_email(
    "ADRESSE_EMAIL_DU_PATIENT",
    "Rappel MediAssist - Test",
    "Bonjour, ceci est un test de rappel de rendez-vous envoyé par MediAssist."
)

print("Résultat :", resultat)
print("Message :", message)
