"""
Uncensored Chat — tampilan sederhana tanpa menu pengaturan.

Urutan provider: Unlid dulu, lalu Inferway. Kalau kuota provider habis,
otomatis pindah ke provider berikutnya.

API key diambil dari Streamlit Secrets (atau env var):
  UNLID_API_KEY, INFERWAY_API_KEY
"""

import os

import streamlit as st
from openai import OpenAI

st.set_page_config(page_title="Uncensored Chat", page_icon="🔥", layout="centered")

# Urutan cadangan: Unlid dulu, lalu Inferway
PROVIDERS = [
    {
        "name": "Unlid",
        "base_url": "https://api.unlid.ai/v1",
        "secret": "UNLID_API_KEY",
        "model": "deepseek-v4.1-flash-abliterated:free",
    },
    {
        "name": "Inferway",
        "base_url": "https://api.inferway.ai/v1",
        "secret": "INFERWAY_API_KEY",
        "model": "qwen/qwen4-35b-a3b-uncensored",
    },
]
QUOTA_CODES = {402, 429}
SYSTEM_PROMPT = ""  # kosongkan jika tidak perlu instruksi khusus

SUGGESTIONS = [
    ("🧠", "Jelaskan fisika kuantum dengan bahasa sederhana"),
    ("💻", "Bikin script Python pencatat kegiatan harian"),
    ("✍️", "Tulis pembuka cerita noir yang puitis"),
    ("🔍", "Bandingkan SQLite vs PostgreSQL untuk app kecil"),
]

CSS = """
<style>
  :root { --ink: #111111; --muted: #6b6b6b; --line: #e6e6e6; --soft: #f5f5f5; }

  #MainMenu, footer, .stDeployButton, [data-testid="stToolbar"],
  [data-testid="stDecoration"], [data-testid="stStatusWidget"],
  [data-testid="stSidebar"], [data-testid="collapsedControl"] { display: none !important; }
  header[data-testid="stHeader"] { background: transparent; }

  .block-container { max-width: 760px; padding-top: 1.2rem; padding-bottom: 7rem; }

  .brand { font-weight: 700; font-size: 1.05rem; color: var(--ink); padding: .4rem 0 1.2rem; }

  .hero { text-align: center; padding: 3.5rem 0 1.6rem; }
  .hero h1 { font-size: 2rem; font-weight: 700; color: var(--ink); margin: 0 0 .5rem; letter-spacing: -.02em; }
  .hero p { color: var(--muted); margin: 0; font-size: .98rem; }

  .stButton > button {
    width: 100%; text-align: left; justify-content: flex-start;
    border-radius: 16px !important; border: 1px solid var(--line) !important;
    background: #fff !important; color: var(--ink) !important;
    padding: .9rem 1rem !important; font-weight: 500; font-size: .92rem;
    min-height: 4.2rem; white-space: normal; line-height: 1.35;
    transition: background .15s, border-color .15s;
  }
  .stButton > button:hover { background: var(--soft) !important; border-color: #d4d4d4 !important; }
  .stButton > button:focus:not(:active) { box-shadow: none !important; }

  [data-testid="stChatMessage"] { background: transparent; padding: .4rem 0; gap: .8rem; }
  [data-testid="stChatMessage"] p, [data-testid="stChatMessage"] li {
    color: var(--ink); line-height: 1.65; font-size: .97rem;
  }
  [data-testid="stChatMessage"]:has([data-testid="chatAvatarIcon-user"]) { flex-direction: row-reverse; }
  [data-testid="stChatMessage"]:has([data-testid="chatAvatarIcon-user"]) [data-testid="stMarkdownContainer"] {
    background: var(--soft); border-radius: 18px; padding: .6rem 1rem; max-width: 85%; margin-left: auto;
  }
  [data-testid="stChatMessage"] [data-testid="stAvatarIcon"] { background: var(--soft); }

  div[data-testid="stBottom"] > div { background: #fff; }
  div[data-testid="stChatInput"] {
    border: 1px solid #d9d9d9; border-radius: 22px;
    box-shadow: 0 6px 24px rgba(0,0,0,.06); background: #fff;
  }
  div[data-testid="stChatInput"]:focus-within { border-color: #9a9a9a; box-shadow: 0 6px 24px rgba(0,0,0,.1); }

  .footnote { text-align: center; color: var(--muted); font-size: .75rem; margin-top: .3rem; }

  @media (max-width: 640px) {
    .hero h1 { font-size: 1.6rem; }
    .block-container { padding-left: 1rem; padding-right: 1rem; }
  }
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)


def _key_for(provider: dict) -> str:
    name = provider["secret"]
    try:
        value = st.secrets.get(name, "")
    except Exception:  # noqa: BLE001 - tidak ada secrets.toml saat lokal
        value = ""
    return (value or os.environ.get(name, "")).strip()


# Provider yang punya key, urutannya tetap
ACTIVE = [(p, _key_for(p)) for p in PROVIDERS]
ACTIVE = [(p, k) for p, k in ACTIVE if k]

st.session_state.setdefault("messages", [])
st.session_state.setdefault("pending", None)


def _queue(text: str) -> None:
    st.session_state.pending = text


st.markdown('<div class="brand">🔥 Uncensored Chat</div>', unsafe_allow_html=True)

typed = st.chat_input("Tanyakan apa saja…", disabled=not ACTIVE)
prompt = st.session_state.pending or typed
st.session_state.pending = None

# Layar awal
if not st.session_state.messages and not prompt:
    st.markdown(
        '<div class="hero"><h1>Apa yang ingin kamu tanyakan?</h1>'
        "<p>Pilih salah satu topik, atau ketik pertanyaanmu di bawah.</p></div>",
        unsafe_allow_html=True,
    )
    if not ACTIVE:
        st.info("Belum ada API key. Tambahkan `UNLID_API_KEY` atau `INFERWAY_API_KEY` di Secrets.")
    cols = st.columns(2)
    for i, (icon, text) in enumerate(SUGGESTIONS):
        cols[i % 2].button(f"{icon}  {text}", key=f"chip_{i}", on_click=_queue, args=(text,),
                           disabled=not ACTIVE)

# Riwayat
for msg in st.session_state.messages:
    avatar = "🧑" if msg["role"] == "user" else "🔥"
    with st.chat_message(msg["role"], avatar=avatar):
        st.markdown(msg["content"])
        if msg.get("via"):
            st.caption(f"Dijawab oleh {msg['via']}")


def _payload() -> list:
    msgs = []
    if SYSTEM_PROMPT.strip():
        msgs.append({"role": "system", "content": SYSTEM_PROMPT.strip()})
    msgs += [{"role": m["role"], "content": m["content"]} for m in st.session_state.messages]
    return msgs


if prompt and ACTIVE:
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user", avatar="🧑"):
        st.markdown(prompt)

    reply, used = "", None
    with st.chat_message("assistant", avatar="🔥"):
        placeholder = st.empty()
        for provider, key in ACTIVE:
            try:
                client = OpenAI(base_url=provider["base_url"], api_key=key)
                stream = client.chat.completions.create(
                    model=provider["model"],
                    messages=_payload(),
                    temperature=0.7,
                    stream=True,
                )
                reply, used = "", provider["name"]
                for chunk in stream:
                    if chunk.choices and chunk.choices[0].delta.content:
                        reply += chunk.choices[0].delta.content
                        placeholder.markdown(reply + " ▌")
                break  # sukses
            except Exception as e:  # noqa: BLE001
                if getattr(e, "status_code", None) in QUOTA_CODES:
                    reply, used = "", None
                    continue  # kuota habis: coba provider berikutnya
                reply, used = f"⚠️ Error ({provider['name']}): {e}", None
                break
        else:
            reply = "⚠️ Kuota semua provider sudah habis. Coba lagi setelah reset pukul 00:00 UTC."

        placeholder.markdown(reply or "_(balasan kosong, coba kirim ulang)_")
        if used:
            st.caption(f"Dijawab oleh {used}")

    st.session_state.messages.append({
        "role": "assistant",
        "content": reply or "_(balasan kosong)_",
        "via": used,
    })

st.markdown('<div class="footnote">Jawaban dari model AI bisa keliru. Cek ulang info penting.</div>',
            unsafe_allow_html=True)
