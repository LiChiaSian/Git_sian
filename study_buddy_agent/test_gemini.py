import os
from dotenv import find_dotenv, load_dotenv
from google import genai
from google.genai.errors import APIError

load_dotenv(find_dotenv())
client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

candidates = [
    "gemini-3.7-flash",
    "gemini-3.6-flash",
    "gemini-3.5-flash",
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
    "gemma-4-31b-it",
]

for model_name in candidates:
    try:
        resp = client.models.generate_content(
            model=model_name,
            contents="請用一句話回覆：連線正常。",
        )
        print(f"[成功] {model_name} -> {resp.text.strip()}")
        break
    except APIError as e:
        print(f"[失敗 {e.code}] {model_name} -> {e.message}")
        