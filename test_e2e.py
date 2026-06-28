"""End-to-end Phase 3 test: pymupdf4llm + Mistral + Supabase (the real stack).

Runs the actual app pipeline (no dummy vectors):
  native PDF  -> extract_and_chunk_pdf -> embed_and_store_chunks (Mistral 1024
  + Supabase insert) -> document_exists -> similarity_search (real retrieval),
and confirms a real scanned/image-only PDF is rejected with a clean ValueError.

Run:  venv\\Scripts\\python.exe test_e2e.py
"""
import io

from dotenv import load_dotenv

load_dotenv()

OWNER = "__e2e_user__"
FNAME = "__e2e_helix__.pdf"
SCANNED_PDF = r"C:\Users\abhishek maurya\OneDrive\Desktop\Documents\data_matching.pdf"

passed = 0
failed = 0


def check(label: str, ok: bool, detail: str = "") -> None:
    global passed, failed
    print(f"  {'[PASS]' if ok else '[FAIL]'} {label}" + (f"  ->  {detail}" if detail else ""))
    if ok:
        passed += 1
    else:
        failed += 1


def _esc(s: str) -> bytes:
    return s.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)").encode("latin-1")


def make_text_pdf(lines: list) -> bytes:
    """Build a single-page PDF rendering each string on its own positioned row."""
    content = b"BT\n/F1 12 Tf\n72 760 Td\n"
    for i, ln in enumerate(lines):
        if i > 0:
            content += b"0 -18 Td\n"
        content += b"(" + _esc(ln) + b") Tj\n"
    content += b"ET"
    header = b"%PDF-1.4\n"
    objs = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
        b"/Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>\nendobj\n",
        b"4 0 obj\n<< /Length " + str(len(content)).encode() + b" >>\nstream\n"
        + content + b"\nendstream\nendobj\n",
        b"5 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
    ]
    body = header
    offsets = []
    for obj in objs:
        offsets.append(len(body))
        body += obj
    xref_pos = len(body)
    xref = b"xref\n0 6\n0000000000 65535 f\r\n"
    for off in offsets:
        xref += ("%010d 00000 n\r\n" % off).encode()
    trailer = (b"trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n"
               + str(xref_pos).encode() + b"\n%%EOF\n")
    return body + xref + trailer


from src.services import db
from src.services.rag import embed_and_store_chunks, extract_and_chunk_pdf

print("=" * 60)
print("PHASE 3 END-TO-END TEST  (pymupdf4llm + Mistral + Supabase)")
print("=" * 60)

try:
    db._get_supabase().table("documents").delete().contains(
        "metadata", {"owner": OWNER, "filename": FNAME}
    ).execute()
except Exception:
    pass

facts = [
    "Helix Dynamics is a renewable energy startup founded in 2021.",
    "The company is headquartered in Pune, India.",
    "The CEO of Helix Dynamics is Priya Nair.",
    "The CTO of Helix Dynamics is Rahul Mehta.",
    "The flagship product is the SolarLeaf solar panel.",
    "The SolarLeaf panel achieves 28 percent energy efficiency.",
    "In 2025 Helix Dynamics raised 12 million dollars in funding.",
]
pdf_bytes = make_text_pdf(facts * 4)

print("\n[1] Extract + chunk (pymupdf4llm + splitter)")
try:
    chunks = extract_and_chunk_pdf(io.BytesIO(pdf_bytes))
    check("text extracted into chunks", len(chunks) > 0, f"{len(chunks)} chunk(s)")
except Exception as e:
    check("extract", False, f"{type(e).__name__}: {str(e)[:90]}")
    chunks = []

print("\n[2] Embed (Mistral 1024) + store (Supabase)")
try:
    embed_and_store_chunks(chunks, FNAME, OWNER)
    check("embed_and_store_chunks ran", True, "real Mistral embed + insert OK")
except Exception as e:
    check("embed + store", False, f"{type(e).__name__}: {str(e)[:90]}")

print("\n[3] document_exists")
try:
    check("doc found after upload", db.document_exists(OWNER, FNAME) is True)
except Exception as e:
    check("document_exists", False, f"{type(e).__name__}: {e}")

print("\n[4] similarity_search (real retrieval)")
try:
    results = db.similarity_search("Who is the CEO of Helix Dynamics?", OWNER, FNAME)
    joined = " ".join(results).lower()
    check("retrieved chunks", len(results) > 0, f"{len(results)} hit(s)")
    check("retrieved content is relevant", "priya nair" in joined, "found CEO fact")
except Exception as e:
    check("similarity_search", False, f"{type(e).__name__}: {str(e)[:90]}")

print("\n[5] Scanned/image-only PDF is rejected cleanly")
try:
    with open(SCANNED_PDF, "rb") as f:
        extract_and_chunk_pdf(io.BytesIO(f.read()))
    check("scanned PDF raises ValueError", False, "no error raised")
except ValueError:
    check("scanned PDF raises ValueError", True, "clean ValueError as designed")
except FileNotFoundError:
    print("  [SKIP] data_matching.pdf not found at expected path")
except Exception as e:
    check("scanned reject", False, f"{type(e).__name__}: {str(e)[:90]}")

print("\n[*] Cleanup")
try:
    db._get_supabase().table("documents").delete().contains(
        "metadata", {"owner": OWNER, "filename": FNAME}
    ).execute()
    check("test rows deleted", True)
except Exception as e:
    check("cleanup", False, f"{type(e).__name__}: {e}")

print("\n" + "=" * 60)
print(f"RESULT: {passed} passed, {failed} failed")
if failed == 0:
    print("        Phase 3 pipeline working on pymupdf4llm + Mistral + Supabase.")
print("=" * 60)
