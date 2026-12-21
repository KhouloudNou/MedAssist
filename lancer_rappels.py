from agent.agent import preparer_rappels_demain

resultat = preparer_rappels_demain()

print(resultat["message"])
print("Emails :", len(resultat["emails"]))
print("Appels :", len(resultat["appels"]))