
import os
import requests

url = "https://openai.rc.asu.edu/v1/chat/completions"

headers = {
    "Authorization": f"Bearer {os.environ['OPENAI_API_KEY']}",
    "Content-Type": "application/json",
}

payload = {
    "model": "qwen-agentworld-35b-a3b",
    "messages": [
        {
            "role": "user",
            "content": "Reply with exactly: Qwen is working"
        }
    ],
}

response = requests.post(
    url,
    headers=headers,
    json=payload,
    timeout=60,
)

response.raise_for_status()
result = response.json()

print("Model:", result["model"])
print("Response:", result["choices"][0]["message"]["content"])
