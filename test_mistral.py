"""Quick Mistral check — does NOT touch app code.

Verifies the Mistral free key can do BOTH things Omera needs:
  1. Chat   (mistral-small)   -> replaces Gemini chat
  2. Embed  (mistral-embed)   -> replaces Gemini embedding

Uses the already-allowed `openai` package against Mistral's
OpenAI-compatible endpoint (https://api.mistral.ai/v1).

Run:  venv\\Scripts\\python.exe test_mistral.py
"""
import os

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

key = os.environ.get("MISTRAL_API", "")
print(f"Key loaded: {key[:8]}...  (length: {len(key)})")

client = OpenAI(api_key=key, base_url="https://api.mistral.ai/v1")

print("\n--- Test 1: CHAT ---")
chat_candidates = ["mistral-small-latest", "open-mistral-7b", "mistral-large-latest"]
chat_ok = False
for model in chat_candidates:
    try:
        r = client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": "Reply with exactly one word: hello"}],
            max_tokens=10,
        )
        print(f"[OK] {model}  ->  {r.choices[0].message.content.strip()}")
        chat_ok = True
        break
    except Exception as e:
        print(f"[--] {model} failed: {type(e).__name__}: {str(e)[:90]}")

print("\n--- Test 2: EMBEDDING (mistral-embed) ---")
embed_ok = False
embed_dims = None
try:
    r = client.embeddings.create(model="mistral-embed", input="hello world")
    embed_dims = len(r.data[0].embedding)
    embed_ok = True
    print(f"[OK] embedding returned  ->  {embed_dims} dims")
    print(f"     Supabase table will need: vector({embed_dims})")
except Exception as e:
    print(f"[FAIL] {type(e).__name__}: {str(e)[:120]}")

print("\n" + "=" * 50)
if chat_ok and embed_ok:
    print("RESULT: Mistral WORKS for both chat + embedding. FREE, no wall.")
    print(f"        Embedding dims = {embed_dims}  (Supabase table -> vector({embed_dims}))")
    print("        -> Humara kaam ho jayega.")
else:
    print("RESULT: Something failed above - see details.")
print("=" * 50)
