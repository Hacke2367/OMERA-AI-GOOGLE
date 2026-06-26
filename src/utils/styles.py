import streamlit as st

_AURORA_CSS = """
<style>
/* ---------- Fonts ---------- */
@import url('https://fonts.googleapis.com/css2?family=Sora:wght@500;600;700&family=Inter:wght@400;500;600&family=JetBrains+Mono:wght@400;500&display=swap');

/* ---------- Design tokens ---------- */
:root {
  --bg-0:       #0B0E18;
  --surface:    #13161F;
  --surface-2:  #1A1E2A;
  --border:     #262B3A;
  --primary:    #7C5CFF;
  --primary-2:  #9D7BFF;
  --accent:     #22D3EE;
  --success:    #34D399;
  --text:       #E7EAF3;
  --text-muted: #8A92A6;
  --radius:     14px;
}

/* ---------- Base / aurora background + grid ---------- */
[data-testid="stAppViewContainer"] {
  background-color: var(--bg-0);
  background-image:
    radial-gradient(1150px 720px at 5% -12%, rgba(124,92,255,0.38), transparent 56%),
    radial-gradient(1050px 700px at 103% -4%, rgba(34,211,238,0.24), transparent 55%),
    radial-gradient(950px 760px at 50% 126%, rgba(157,123,255,0.22), transparent 55%),
    linear-gradient(rgba(124,92,255,0.07) 1px, transparent 1px),
    linear-gradient(90deg, rgba(34,211,238,0.06) 1px, transparent 1px);
  background-size: auto, auto, auto, 46px 46px, 46px 46px;
  background-attachment: fixed;
}
[data-testid="stHeader"] { background: transparent; }
[data-testid="stMain"], section.main { background: transparent; }
[data-testid="stMain"] .block-container {
  padding-top: 1.4rem;
  max-width: 100%;
  background: transparent;
}

html, body, [data-testid="stAppViewContainer"], .stMarkdown, p, span, label, div {
  font-family: 'Inter', system-ui, sans-serif;
  color: var(--text);
}
h1, h2, h3, h4, [data-testid="stHeading"] {
  font-family: 'Sora', sans-serif !important;
  letter-spacing: -0.02em;
  color: var(--text);
}

/* ---------- Buttons (primary) ---------- */
.stButton > button {
  font-family: 'Sora', sans-serif;
  font-weight: 600;
  border-radius: 12px;
  border: 1px solid transparent;
  background: linear-gradient(135deg, var(--primary), var(--primary-2));
  color: #fff;
  padding: 0.55rem 1.1rem;
  box-shadow: 0 4px 20px rgba(124,92,255,0.30);
  transition: all 0.2s ease;
}
.stButton > button:hover {
  transform: translateY(-1px);
  box-shadow: 0 7px 26px rgba(124,92,255,0.48);
  border-color: transparent;
  color: #fff;
}
.stButton > button:active { transform: translateY(0); }

/* ---------- Buttons (secondary / ghost) ---------- */
.stButton > button[kind="secondary"] {
  background: transparent;
  border: 1px solid var(--border);
  color: var(--text-muted);
  box-shadow: none;
}
.stButton > button[kind="secondary"]:hover {
  border-color: var(--primary);
  background: rgba(124,92,255,0.08);
  color: #fff;
  box-shadow: 0 4px 16px rgba(124,92,255,0.18);
}

/* ---------- Text & chat inputs ---------- */
[data-testid="stTextInput"] input,
[data-testid="stChatInput"] textarea {
  background: var(--surface-2) !important;
  border: 1px solid var(--border) !important;
  border-radius: 12px !important;
  color: var(--text) !important;
}
[data-testid="stTextInput"] input:focus,
[data-testid="stChatInput"] textarea:focus {
  border-color: var(--primary) !important;
  box-shadow: 0 0 0 3px rgba(124,92,255,0.18) !important;
}
[data-testid="stChatInput"] {
  background: transparent;
  border-radius: 14px;
}

/* ---------- Result cards (st.container border) ---------- */
[data-testid="stVerticalBlockBorderWrapper"] {
  background: var(--surface);
  border: 1px solid var(--border) !important;
  border-radius: var(--radius);
  transition: all 0.2s ease;
}
[data-testid="stVerticalBlockBorderWrapper"]:hover {
  border-color: var(--primary) !important;
  transform: translateY(-2px);
  box-shadow: 0 10px 28px rgba(0,0,0,0.35), 0 4px 18px rgba(124,92,255,0.16);
}
[data-testid="stVerticalBlockBorderWrapper"] a {
  color: var(--accent) !important;
  text-decoration: none;
  font-weight: 600;
}
[data-testid="stVerticalBlockBorderWrapper"] a:hover { text-decoration: underline; }
[data-testid="stCaptionContainer"] {
  font-family: 'JetBrains Mono', monospace;
  color: var(--text-muted) !important;
}

/* ---------- Chat bubbles ---------- */
[data-testid="stChatMessage"] {
  background: var(--surface-2);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 0.5rem 0.9rem;
  margin-bottom: 0.55rem;
}
[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]),
[data-testid="stChatMessage"]:has([data-testid="chatAvatarIcon-user"]) {
  background: linear-gradient(135deg, rgba(124,92,255,0.22), rgba(157,123,255,0.10));
  border-color: rgba(124,92,255,0.45);
}

/* ---------- File uploader ---------- */
[data-testid="stFileUploaderDropzone"] {
  background: var(--surface);
  border: 1.5px dashed var(--border);
  border-radius: var(--radius);
}
[data-testid="stFileUploaderDropzone"]:hover { border-color: var(--primary); }

/* ---------- Expanders ---------- */
[data-testid="stExpander"] details {
  background: var(--surface);
  border: 1px solid var(--border);
  border-left: 3px solid var(--primary);
  border-radius: 12px;
  overflow: hidden;
}

/* ---------- Selectbox / Toggle ---------- */
[data-testid="stSelectbox"] div[data-baseweb="select"] > div {
  background: var(--surface-2);
  border: 1px solid var(--border);
  border-radius: 10px;
}
[data-testid="stToggle"] { color: var(--text-muted); }

/* ---------- Alerts ---------- */
[data-testid="stAlert"] {
  border-radius: 12px;
  border: 1px solid var(--border);
}

/* ---------- Scrollbars ---------- */
::-webkit-scrollbar { width: 9px; height: 9px; }
::-webkit-scrollbar-track { background: transparent; }
::-webkit-scrollbar-thumb { background: var(--border); border-radius: 8px; }
::-webkit-scrollbar-thumb:hover { background: var(--primary); }

/* ========== Brand components ========== */

.omera-wordmark {
  font-family: 'Sora', sans-serif;
  font-weight: 700;
  font-size: 2.9rem;
  letter-spacing: 0.04em;
  background: linear-gradient(135deg, var(--primary-2), var(--accent));
  -webkit-background-clip: text;
  background-clip: text;
  -webkit-text-fill-color: transparent;
  margin: 0;
}
.omera-sub { color: var(--text-muted); font-size: 0.96rem; margin-top: 0.35rem; }

/* Header bar */
.omera-header {
  display: flex; align-items: center; justify-content: space-between;
  padding: 0.5rem 0.2rem 0.85rem;
  border-bottom: 1px solid var(--border);
  margin-bottom: 0.6rem;
}
.omera-brand {
  font-family: 'Sora', sans-serif; font-weight: 700; font-size: 1.35rem;
  letter-spacing: 0.05em;
  background: linear-gradient(135deg, var(--primary-2), var(--accent));
  -webkit-background-clip: text; background-clip: text; -webkit-text-fill-color: transparent;
}
.omera-userpill {
  display: inline-flex; align-items: center; gap: 0.55rem;
  background: var(--surface-2); border: 1px solid var(--border);
  border-radius: 999px; padding: 0.3rem 0.85rem 0.3rem 0.35rem;
  font-weight: 500; color: var(--text);
}
.omera-avatar {
  width: 28px; height: 28px; border-radius: 50%;
  display: inline-flex; align-items: center; justify-content: center;
  font-family: 'Sora', sans-serif; font-weight: 700; font-size: 0.85rem; color: #fff;
  background: linear-gradient(135deg, var(--primary), var(--accent));
}

/* Panel title with accent underline */
.omera-panel-title {
  font-family: 'Sora', sans-serif; font-weight: 700; font-size: 1.22rem;
  display: inline-block;
  padding-bottom: 0.32rem; margin-bottom: 0.6rem;
  border-bottom: 2px solid var(--primary);
  background: linear-gradient(135deg, #FFFFFF 0%, var(--accent) 110%);
  -webkit-background-clip: text; background-clip: text; -webkit-text-fill-color: transparent;
}
</style>
"""


def inject_global_css() -> None:
    """Inject the Omera 'Aurora' design system stylesheet into the app."""
    st.markdown(_AURORA_CSS, unsafe_allow_html=True)
