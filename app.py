"""
🔥 DeepSeek Uncensored Chat — Streamlit app.

Terhubung ke Unlid API (OpenAI-compatible) dengan model
DeepSeek V4.1 Flash Abliterated.

API key diambil dari (urutan prioritas):
  1. kolom input di halaman
  2. Streamlit Secrets  -> UNLID_API_KEY
  3. env var            -> UNLID_API_KEY
"""

import os

import streamlit as st
from openai import OpenAI

st.set_page_config(
    page_title="DeepSeek Uncensored Chat",
    page_icon="🔥",
    layout="centered",
)

BASE_URL = "https://api.unlid.ai/v1"
KEY_URL = "https://console.unlid.ai"
MODELS = {
    "deepseek-v4.1-flash-abliterated:free": "gratis · 15 req/hari",
    "deepseek-v4.1-flash-abliterated": "berbayar · per token · context 1M",
}
SUGGESTIONS = [
    "🧠 Jelaskan fisika kuantum dengan bahasa sederhana",
    "💻 Bikin script Python pencatat kegiatan harian",
    "✍️ Tulis pembuka cerita noir yang puitis",
    "🔍 Bandingkan SQLite vs PostgreSQL untuk app kecil",
]

CSS = """
<style>
  #MainMenu, footer, .stDeployButton, [data-testid="stToolbar"],
  [data-testid="stDecoration"] { display: none !important; }
  header[data-testid="stHeader"] { background: transparent; }

  .block-container { max-width: 860px; padding-top: 1.5rem; padding-bottom: 4rem; }

  .hero {
    background: linear-gradient(135deg, #1b2340 0%, #241b3a 55%, #3a1d3f 100%);
    border: 1px solid rgba(255,255,255,.08);
    border-radius: 20px; padding: 1.5rem 1.6rem; margin-bottom: 1rem;
  }
  .hero h1 { font-size: 1.9rem; margin: 0; letter-spacing: -.02em; line-height: 1.2; }
  .hero p { color: #9aa7bd; margin: .45rem 0 0; font-size: .95rem; line-height: 1.5; }
  .grad {
    background: linear-gradient(90deg, #8b5cf6, #ec4899, #f97316);
    -webkit-background-clip: text; background-clip: text; color: transparent;
  }

  .status {
    display: inline-block; font-size: .82rem; padding: .3rem .8rem; border-radius: 999px;
    border: 1px solid; margin: 0 0 .8rem;
  }
  .status.ok { color: #7ee2a8; border-color: rgba(52,211,153,.4); }
  .status.warn { color: #fbbf24; border-color: rgba(251,191,36,.4); }

  .welcome { text-align: center; color: #9aa7bd; padding: 1.6rem 0 .6rem; }
  .welcome h2 { color: #e6edf3; font-size: 1.35rem; margin: 0 0 .3rem; }

  div[data-testid="stExpander"] {
    border: 1px solid rgba(139,92,246,.3) !important; border-radius: 14px !important;
    background: rgba(139,92,246,.06);
  }

  .stButton > button, .stLinkButton > a {
    border-radius: 12px !important; border: 1px solid rgba(255,255,255,.12) !important;
    background: rgba(255,255,255,.04) !important; font-weight: 600;
  }
  .stButton > button:hover, .stLinkButton > a:hover {
    border-color: #8b5cf6 !important; background: rgba(139,92,246,.15) !important;
  }

  [data-testid="stChatMessage"] {
    background: #161b22; border: 1px solid rgba(255,255,255,.07);
    border-radius: 16px; padding: .8rem 1rem; margin-bottom: .7rem;
  }
  [data-testid="stChatMessage"]:has([data-testid="chatAvatarIcon-user"]) {
    background: linear-gradient(135deg, rgba(109,40,217,.35), rgba(139,92,246,.25));
    border-color: rgba(139,92,246,.35);
  }

  div[data-testid="stChatInput"] { border-radius: 14px; }
  div[data-testid="stChatInput"]:focus-within {
    box-shadow: 0 0 0 3px rgba(139,92,246,.2);
  }

  @media (max-width: 640px) {
    .hero h1 { font-size: 1.5rem; }
  }
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)


# ---------- State ----------
def _default_key() -> str:
    try:
        secret = st.secrets.get("UNLID_API_KEY", "")
    except Exception:  # noqa: BLE001 - tidak ada secrets.toml saat lokal
        secret = ""
    return secret or os.environ.get("UNLID_API_KEY", "")


st.session_state.setdefault("messages", [])
st.session_state.setdefault("api_key_input", _default_key())
st.session_state.setdefault("model", "deepseek-v4.1-flash-abliterated:free")
st.session_state.setdefault("temperature", 0.7)
st.session_state.setdefault("system_prompt", "")
st.session_state.setdefault("pending", None)


def _queue(text: str) -> None:
    st.session_state.pending = text


def _clear() -> None:
    st.session_state.messages = []


# ---------- Header ----------
st.markdown(
    """
    <div class="hero">
      <h1>🔥 DeepSeek <span class="grad">Uncensored</span> Chat</h1>
      <p>DeepSeek V4.1 Flash <b>Abliterated</b>: refusal dibuang dari weights-nya,
      bukan sekadar lewat prompt. Gratis untuk dicoba.</p>
    </div>
    """,
    unsafe_allow_html=True,
)

# ---------- Pengaturan (di halaman utama, bukan sidebar) ----------
has_key = bool(st.session_state.api_key_input.strip())
with st.expander("🔑 API key & pengaturan", expanded=not has_key):
    st.text_input(
        "API key Unlid",
        key="api_key_input",
        type="password",
        placeholder="ul-…",
        help="Daftar gratis di console.unlid.ai → API Keys (tanpa kartu).",
    )
    st.link_button("Ambil API key gratis →", KEY_URL)

    st.selectbox(
        "Model",
        list(MODELS),
        key="model",
        format_func=lambda m: f"{m}  ({MODELS[m]})",
    )
    st.slider("Temperature", 0.0, 1.5, key="temperature", step=0.05)
    st.text_area(
        "System prompt (opsional)",
        key="system_prompt",
        height=90,
        placeholder="Kosongkan kalau tidak perlu…",
    )
    st.caption(
        "Free tier Unlid: 15 request/hari, reset 00:00 UTC, context 16K, "
        "output maks 1024 token. Top-up $5 sekali → 50 request/hari."
    )
    st.button("🧹 Bersihkan percakapan", on_click=_clear)

if has_key:
    st.markdown('<span class="status ok">✅ API key terpasang</span>', unsafe_allow_html=True)
else:
    st.markdown(
        '<span class="status warn">⚠️ Belum ada API key. Buka "API key &amp; pengaturan" di atas.</span>',
        unsafe_allow_html=True,
    )

# ---------- Ambil prompt (dari input atau chip saran) ----------
typed = st.chat_input("Tulis pesan…")
prompt = st.session_state.pending or typed
st.session_state.pending = None

# ---------- Welcome + saran ----------
if not st.session_state.messages and not prompt:
    st.markdown(
        '<div class="welcome"><h2>Mau ngobrol soal apa hari ini?</h2>'
        "Tulis pesan di bawah, atau pilih salah satu topik cepat.</div>",
        unsafe_allow_html=True,
    )
    cols = st.columns(2)
    for i, text in enumerate(SUGGESTIONS):
        cols[i % 2].button(text, key=f"chip_{i}", on_click=_queue, args=(text,))

# ---------- Riwayat ----------
for msg in st.session_state.messages:
    avatar = "🧑" if msg["role"] == "user" else "🔥"
    with st.chat_message(msg["role"], avatar=avatar):
        st.markdown(msg["content"])

# ---------- Kirim ke Unlid ----------
if prompt:
    api_key = st.session_state.api_key_input.strip()
    if not api_key:
        st.warning("Isi API key Unlid dulu di bagian **🔑 API key & pengaturan** di atas.")
        st.stop()

    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user", avatar="🧑"):
        st.markdown(prompt)

    with st.chat_message("assistant", avatar="🔥"):
        placeholder = st.empty()
        reply = ""
        try:
            client = OpenAI(base_url=BASE_URL, api_key=api_key)
            payload = []
            if st.session_state.system_prompt.strip():
                payload.append({"role": "system", "content": st.session_state.system_prompt.strip()})
            payload += [{"role": m["role"], "content": m["content"]} for m in st.session_state.messages]

            stream = client.chat.completions.create(
                model=st.session_state.model,
                messages=payload,
                temperature=st.session_state.temperature,
                stream=True,
            )
            for chunk in stream:
                if chunk.choices and chunk.choices[0].delta.content:
                    reply += chunk.choices[0].delta.content
                    placeholder.markdown(reply + " ▌")
            placeholder.markdown(reply or "_(balasan kosong, coba kirim ulang)_")
        except Exception as e:  # noqa: BLE001
            reply = f"⚠️ Error: {e}"
            placeholder.error(reply)

    st.session_state.messages.append({"role": "assistant", "content": reply})
