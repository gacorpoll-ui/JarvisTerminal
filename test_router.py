import requests
import sys

# Memaksa output stdout untuk menggunakan encoding UTF-8
sys.stdout.reconfigure(encoding='utf-8')

ROUTER_API_KEY = "sk-4af290ddedbe6b4b-g1foz4-55e33f8dn"
ROUTER_BASE_URL = "http://localhost:20128/v1"

def test_chat():
    url = f"{ROUTER_BASE_URL}/chat/completions"
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {ROUTER_API_KEY}"
    }
    payload = {
        "model": "gemini-2.5-flash", 
        "messages": [{"role": "user", "content": "Hai"}]
    }
    
    print(f"Mengirim request ke: {url}")
    
    try:
        response = requests.post(url, headers=headers, json=payload, timeout=5)
        print(f"Status Code: {response.status_code}")
        print(f"Raw Response: {response.text}")
    except Exception as e:
        print(f"Request failed: {e}")

test_chat()
