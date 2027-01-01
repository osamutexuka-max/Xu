"""
DeepSeek Uncensored Chat — Streamlit app dengan tampilan gaya Arena.

Mendukung beberapa provider OpenAI-compatible:
  • Inferway  — akun gratis, 1,5 juta token/hari (Qwen4 35B-A3B Uncensored)
  • Unlid     — gratis 15 request/hari (DeepSeek V4.1 Flash Abliterated)

API key diambil dari (urutan prioritas):
  1. kolom di menu Pengaturan (⚙️ kanan atas)
  2. Streamlit Secrets  -> INFERWAY_API_KEY / UNLID_API_KEY
  3. env var            -> INFERWAY_API_KEY / UNLID_API_KEY
"""

import os

import streamlit as st
from openai import OpenAI

st.set_page_config(
    page_title="Uncensored Chat",
    page_icon="🔥",
    layout="centered",
)

PROVIDERS = {
    "Inferway": {
        "base_url": "https://api.inferway.ai/v1",
        "key_url": "https://inferway.ai/sign-up",
        "secret": "INFERWAY_API_KEY",
        "models": {
            "qwen/qwen4-35b-a3b-uncensored": "gratis · 1,5 juta token/hari",
        },
        "key_hint": "Key dimulai dengan inferway_live_",
    },
    "Unlid": {
        "base_url": "https://api.unlid.ai/v1",
        "key_url": "https://console.unlid.ai",
        "secret": "UNLID_API_KEY",
        "models": {
            "deepseek-v4.1-flash-abliterated:free": "gratis · 15 request/hari",
            "deepseek-v4.1-flash-abliterated": "berbayar · per token · context 1M",
        },
        "key_hint": "Daftar gratis di console.unlid.ai, tanpa kartu",
    },
}
DEFAULT_PROVIDER = "Unlid"
# Urutan cadangan saat kuota provider habis (Unlid dulu, lalu Inferway)
FALLBACK_ORDER = ["Unlid", "Inferway"]
QUOTA_CODES = {402, 429}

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

  /* Top bar */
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

  /* Composer di bawah */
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
def _secret_key(provider: str) -> str:
    name = PROVIDERS[provider]["secret"]
    try:
        value = st.secrets.get(name, "")
    except Exception:  # noqa: BLE001 - tidak ada secrets.toml saat lokal
        value = ""
    return value or os.environ.get(name, "")


st.session_state.setdefault("messages", [])
st.session_state.setdefault("provider", DEFAULT_PROVIDER)
for _name in PROVIDERS:
    st.session_state.setdefault(f"key_{_name}", _secret_key(_name))
    st.session_state.setdefault(f"model_{_name}", next(iter(PROVIDERS[_name]["models"])))
st.session_state.setdefault("temperature", 0.7)
st.session_state.setdefault("auto_switch", True)
st.session_state.setdefault("system_prompt", "")
st.session_state.setdefault("pending", None)


def _queue(text: str) -> None:
    st.session_state.pending = text


def _clear() -> None:
    st.session_state.messages = []


# ---------- Top bar ----------
provider = st.session_state.provider
cfg = PROVIDERS[provider]
model = st.session_state[f"model_{provider}"]
model_short = f"{provider} · {model.split('/')[-1].replace(':free', ' (gratis)')}"

col_brand, col_settings = st.columns([4, 1], vertical_alignment="center")
with col_brand:
    st.markdown(
        f'<div class="topbar"><span class="brand">🔥 Uncensored Chat</span>'
        f'<span class="model-chip"><span class="dot"></span>{model_short}</span></div>',
        unsafe_allow_html=True,
    )
with col_settings:
    with st.popover("⚙️ Pengaturan", use_container_width=True):
        st.selectbox("Provider", list(PROVIDERS), key="provider")
        provider = st.session_state.provider
        cfg = PROVIDERS[provider]

        st.text_input(
            f"API key {provider}",
            key=f"key_{provider}",
            type="password",
            placeholder="Tempel API key…",
            help=cfg["key_hint"],
        )
        st.link_button(f"Ambil API key {provider} →", cfg["key_url"], use_container_width=True)

        st.selectbox(
            "Model",
            list(cfg["models"]),
            key=f"model_{provider}",
            format_func=lambda m: f"{m} ({cfg['models'][m]})",
        )
        st.toggle("Ganti provider otomatis saat kuota habis", key="auto_switch",
                  help="Urutan: Unlid → Inferway. Hanya provider yang sudah ada key-nya.")
        st.slider("Temperature", 0.0, 1.5, key="temperature", step=0.05)
        st.text_area(
            "System prompt (opsional)",
            key="system_prompt",
            height=90,
            placeholder="Kosongkan kalau tidak perlu…",
        )
        st.caption(
            "Inferway: 1,5 juta token/hari gratis, reset 00:00 UTC. "
            "Unlid: 15 request/hari gratis, reset 00:00 UTC."
        )
        st.button("🧹 Bersihkan percakapan", on_click=_clear, use_container_width=True)

# Nilai aktif setelah widget pengaturan diperbarui
provider = st.session_state.provider
cfg = PROVIDERS[provider]
api_key = st.session_state.get(f"key_{provider}", "").strip()
has_key = bool(api_key)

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
        st.info(
            f"Belum ada API key untuk **{provider}**. Buka **⚙️ Pengaturan** di kanan atas "
            "dan tempel key-nya."
        )
    cols = st.columns(2)
    for i, (icon, text) in enumerate(SUGGESTIONS):
        cols[i % 2].button(f"{icon}  {text}", key=f"chip_{i}", on_click=_queue, args=(text,))

# ---------- Riwayat ----------
for msg in st.session_state.messages:
    avatar = "🧑" if msg["role"] == "user" else "🔥"
    with st.chat_message(msg["role"], avatar=avatar):
        st.markdown(msg["content"])
        if msg.get("via"):
            st.caption(f"Dijawab oleh {msg['via']}")

# ---------- Kirim ke provider ----------
def _payload() -> list:
    msgs = []
    if st.session_state.system_prompt.strip():
        msgs.append({"role": "system", "content": st.session_state.system_prompt.strip()})
    msgs += [{"role": m["role"], "content": m["content"]} for m in st.session_state.messages]
    return msgs


def _open_stream(name: str):
    """Buka stream ke provider `name`. Error kuota dilempar ke pemanggil."""
    pcfg = PROVIDERS[name]
    pkey = st.session_state.get(f"key_{name}", "").strip()
    client = OpenAI(base_url=pcfg["base_url"], api_key=pkey)
    return client.chat.completions.create(
        model=st.session_state[f"model_{name}"],
        messages=_payload(),
        temperature=st.session_state.temperature,
        stream=True,
    )


def _is_quota_error(exc: Exception) -> bool:
    return getattr(exc, "status_code", None) in QUOTA_CODES


if prompt:
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user", avatar="🧑"):
        st.markdown(prompt)

    # Kandidat provider: provider aktif saja, atau seluruh urutan cadangan
    if st.session_state.auto_switch:
        candidates = list(FALLBACK_ORDER)  # selalu Unlid dulu, lalu Inferway
    else:
        candidates = [provider]
    candidates = [p for p in candidates if st.session_state.get(f"key_{p}", "").strip()]

    reply, used, notes = "", None, []
    with st.chat_message("assistant", avatar="🔥"):
        if not candidates:
            st.warning(f"Belum ada API key untuk {provider}. Isi dulu di **⚙️ Pengaturan**.")
            st.stop()

        placeholder = st.empty()
        for name in candidates:
            try:
                stream = _open_stream(name)
                used = name
                for chunk in stream:
                    if chunk.choices and chunk.choices[0].delta.content:
                        reply += chunk.choices[0].delta.content
                        placeholder.markdown(reply + " ▌")
                break  # sukses
            except Exception as e:  # noqa: BLE001
                if _is_quota_error(e) and st.session_state.auto_switch:
                    notes.append(f"{name}: kuota habis, pindah ke provider berikutnya")
                    reply = ""
                    continue
                reply = f"⚠️ Error ({name}): {e}"
                used = name
                break
        else:
            reply = "⚠️ Semua provider yang punya key sudah habis kuotanya. Coba lagi besok (reset 00:00 UTC)."

        placeholder.markdown(reply or "_(balasan kosong, coba kirim ulang)_")
        if used and not reply.startswith("⚠️"):
            st.caption(f"Dijawab oleh {used}")
        for n in notes:
            st.caption(f"ℹ️ {n}")

    st.session_state.messages.append({
        "role": "assistant",
        "content": reply or "_(balasan kosong)_",
        "via": used if reply and not reply.startswith("⚠️") else None,
    })

st.markdown(
    '<div class="footnote">Jawaban dari model AI bisa keliru. Cek ulang info penting.</div>',
    unsafe_allow_html=True,
)
