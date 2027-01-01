"""
DeepSeek Uncensored Chat — Streamlit app dengan tampilan gaya Arena.

Terhubung ke Unlid API (OpenAI-compatible), model DeepSeek V4.1 Flash Abliterated.

API key diambil dari (urutan prioritas):
  1. kolom di menu Pengaturan (ikon ⚙️ di pojok kanan atas)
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
    "deepseek-v4.1-flash-abliterated:free": "Gratis · 15 req/hari",
    "deepseek-v4.1-flash-abliterated": "Berbayar · per token · context 1M",
}
SUGGESTIONS = [
    ("🧠", "Jelaskan fisika kuantum dengan bahasa sederhana"),
    ("💻", "Bikin script Python pencatat kegiatan harian"),
    ("✍️", "Tulis pembuka cerita noir yang puitis"),
    ("🔍", "Bandingkan SQLite vs PostgreSQL untuk app kecil"),
]

CSS = """
<style>
  :root {
    --ink: #111111;
    --muted: #6b6b6b;
    --line: #e6e6e6;
    --soft: #f5f5f5;
  }

  /* Bersihkan chrome Streamlit */
  #MainMenu, footer, .stDeployButton, [data-testid="stToolbar"],
  [data-testid="stDecoration"], [data-testid="stStatusWidget"] { display: none !important; }
  header[data-testid="stHeader"] { background: transparent; }

  .block-container {
    max-width: 760px;
    padding-top: 1rem;
    padding-bottom: 7rem;
  }

  /* Top bar: nama model + tombol pengaturan */
  .topbar {
    display: flex; align-items: center; justify-content: space-between;
    padding: .4rem 0 1.2rem;
  }
  .brand { font-weight: 700; font-size: 1.05rem; color: var(--ink); letter-spacing: -.01em; }
  .model-chip {
    display: inline-flex; align-items: center; gap: .4rem;
    font-size: .85rem; color: var(--ink);
    border: 1px solid var(--line); border-radius: 999px;
    padding: .35rem .8rem; background: #fff;
  }
  .model-chip .dot { width: .5rem; height: .5rem; border-radius: 50%; background: #22c55e; }

  /* Popover pengaturan */
  div[data-testid="stPopover"] button {
    border-radius: 999px !important; border: 1px solid var(--line) !important;
    background: #fff !important; color: var(--ink) !important; font-weight: 600;
  }

  /* Layar awal */
  .hero { text-align: center; padding: 3.5rem 0 1.6rem; }
  .hero h1 {
    font-size: 2rem; font-weight: 700; color: var(--ink);
    margin: 0 0 .5rem; letter-spacing: -.02em;
  }
  .hero p { color: var(--muted); margin: 0; font-size: .98rem; }

  /* Kartu saran */
  .stButton > button {
    width: 100%; text-align: left; justify-content: flex-start;
    border-radius: 16px !important; border: 1px solid var(--line) !important;
    background: #fff !important; color: var(--ink) !important;
    padding: .9rem 1rem !important; font-weight: 500; font-size: .92rem;
    min-height: 4.2rem; white-space: normal; line-height: 1.35;
    transition: background .15s, border-color .15s;
  }
  .stButton > button:hover {
    background: var(--soft) !important; border-color: #d4d4d4 !important;
  }
  .stButton > button:focus:not(:active) { box-shadow: none !important; }

  /* Pesan chat */
  [data-testid="stChatMessage"] {
    background: transparent; padding: .4rem 0; gap: .8rem;
  }
  [data-testid="stChatMessage"] p, [data-testid="stChatMessage"] li {
    color: var(--ink); line-height: 1.65; font-size: .97rem;
  }
  [data-testid="stChatMessage"]:has([data-testid="chatAvatarIcon-user"]) {
    flex-direction: row-reverse; justify-content: flex-start;
  }
  [data-testid="stChatMessage"]:has([data-testid="chatAvatarIcon-user"]) [data-testid="stMarkdownContainer"] {
    background: var(--soft); border-radius: 18px; padding: .6rem 1rem;
    max-width: 85%; margin-left: auto;
  }
  [data-testid="stChatMessage"] [data-testid="stAvatarIcon"] { background: var(--soft); }

  /* Composer di bawah, gaya Arena */
  div[data-testid="stBottom"] > div { background: #fff; }
  div[data-testid="stChatInput"] {
    border: 1px solid #d9d9d9; border-radius: 22px;
    box-shadow: 0 6px 24px rgba(0,0,0,.06);
    background: #fff;
  }
  div[data-testid="stChatInput"]:focus-within {
    border-color: #9a9a9a; box-shadow: 0 6px 24px rgba(0,0,0,.1);
  }
  div[data-testid="stChatInput"] textarea { font-size: .97rem; }

  .footnote {
    text-align: center; color: var(--muted); font-size: .75rem; margin-top: .3rem;
  }

  @media (max-width: 640px) {
    .hero h1 { font-size: 1.6rem; }
    .block-container { padding-left: 1rem; padding-right: 1rem; }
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


# ---------- Top bar ----------
model_short = "DeepSeek V4.1 Flash · Abliterated"
col_brand, col_settings = st.columns([4, 1], vertical_alignment="center")
with col_brand:
    st.markdown(
        f'<div class="topbar"><span class="brand">🔥 Uncensored Chat</span>'
        f'<span class="model-chip"><span class="dot"></span>{model_short}</span></div>',
        unsafe_allow_html=True,
    )
with col_settings:
    with st.popover("⚙️ Pengaturan", use_container_width=True):
        st.text_input(
            "API key Unlid",
            key="api_key_input",
            type="password",
            placeholder="ul-…",
            help="Daftar gratis di console.unlid.ai → API Keys (tanpa kartu).",
        )
        st.link_button("Ambil API key gratis →", KEY_URL, use_container_width=True)
        st.selectbox(
            "Model",
            list(MODELS),
            key="model",
            format_func=lambda m: f"{m} ({MODELS[m]})",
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
            "output maks 1024 token."
        )
        st.button("🧹 Bersihkan percakapan", on_click=_clear, use_container_width=True)

has_key = bool(st.session_state.api_key_input.strip())

# ---------- Ambil prompt (dari input atau kartu saran) ----------
typed = st.chat_input("Tanyakan apa saja…")
prompt = st.session_state.pending or typed
st.session_state.pending = None

# ---------- Layar awal ----------
if not st.session_state.messages and not prompt:
    st.markdown(
        '<div class="hero"><h1>Apa yang ingin kamu tanyakan?</h1>'
        "<p>Pilih salah satu topik, atau ketik pertanyaanmu di bawah.</p></div>",
        unsafe_allow_html=True,
    )
    if not has_key:
        st.info("Belum ada API key. Buka **⚙️ Pengaturan** di kanan atas dan tempel key Unlid kamu.")
    cols = st.columns(2)
    for i, (icon, text) in enumerate(SUGGESTIONS):
        cols[i % 2].button(f"{icon}  {text}", key=f"chip_{i}", on_click=_queue, args=(text,))

# ---------- Riwayat ----------
for msg in st.session_state.messages:
    avatar = "🧑" if msg["role"] == "user" else "🔥"
    with st.chat_message(msg["role"], avatar=avatar):
        st.markdown(msg["content"])

# ---------- Kirim ke Unlid ----------
if prompt:
    api_key = st.session_state.api_key_input.strip()
    if not api_key:
        st.warning("Isi API key Unlid dulu di **⚙️ Pengaturan** (kanan atas).")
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

st.markdown(
    '<div class="footnote">Jawaban dari model AI bisa keliru. Cek ulang info penting.</div>',
    unsafe_allow_html=True,
)
