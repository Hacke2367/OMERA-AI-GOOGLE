"""Quick Supabase check — confirms the SQL you ran actually worked.

Verifies:
  1. Connection (URL + key)
  2. documents table reachable
  3. Insert works at vector(1024)  -> proves table dims + RLS is OFF
  4. match_documents RPC works at 1024
  5. Cleans up its own test row

Run:  venv\\Scripts\\python.exe test_supabase.py
"""
import os

from dotenv import load_dotenv
from supabase import create_client

load_dotenv()

OWNER = "__supabase_check__"
FNAME = "__check__.pdf"

url = os.environ.get("SUPABASE_URL", "")
key = os.environ.get("SUPABASE_KEY", "")
print(f"URL: {url[:35]}...")
print(f"KEY: {key[:12]}...  (length {len(key)})")

ok = True
sb = None

print("\n--- 1: Connect + table reachable ---")
try:
    sb = create_client(url, key)
    sb.table("documents").select("id").limit(1).execute()
    print("[OK] connected, documents table reachable")
except Exception as e:
    ok = False
    print(f"[FAIL] {type(e).__name__}: {str(e)[:120]}")

print("\n--- 2: Insert at vector(1024)  (proves dims + RLS off) ---")
if sb:
    try:
        sb.table("documents").delete().contains(
            "metadata", {"owner": OWNER, "filename": FNAME}
        ).execute()
        sb.table("documents").insert({
            "content": "supabase connectivity check",
            "embedding": [0.01] * 1024,
            "metadata": {"owner": OWNER, "filename": FNAME},
        }).execute()
        print("[OK] inserted 1024-dim row  ->  table is vector(1024) AND RLS is off")
    except Exception as e:
        ok = False
        msg = str(e)
        if "row-level security" in msg:
            print("[FAIL] RLS still ON - run: alter table documents disable row level security;")
        elif "expected" in msg and "dimensions" in msg:
            print(f"[FAIL] dimension mismatch - table is NOT 1024. Detail: {msg[:100]}")
        else:
            print(f"[FAIL] {type(e).__name__}: {msg[:120]}")

print("\n--- 3: match_documents RPC at 1024 ---")
if sb and ok:
    try:
        res = sb.rpc("match_documents", {
            "query_embedding": [0.01] * 1024,
            "match_count": 4,
            "filter": {"owner": OWNER, "filename": FNAME},
        }).execute()
        n = len(res.data or [])
        print(f"[OK] RPC works  ->  returned {n} row(s)")
    except Exception as e:
        ok = False
        print(f"[FAIL] {type(e).__name__}: {str(e)[:120]}")

print("\n--- cleanup ---")
if sb:
    try:
        sb.table("documents").delete().contains(
            "metadata", {"owner": OWNER, "filename": FNAME}
        ).execute()
        print("[OK] test row deleted")
    except Exception as e:
        print(f"[--] cleanup: {type(e).__name__}: {str(e)[:80]}")

print("\n" + "=" * 50)
print("RESULT: Supabase FULLY READY for 1024-dim Mistral." if ok
      else "RESULT: Something needs fixing - see [FAIL] above.")
print("=" * 50)
