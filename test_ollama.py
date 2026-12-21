
import requests

url = "http://localhost:11434/api/generate"

data = {
    "model": "qwen2.5:3b",
    "prompt": "Bonjour, présente-toi en français.",
    "stream": False
}

response = requests.post(url, json=data)
response.raise_for_status()

result = response.json()

print("Réponse de Qwen :")
print(result["response"])
