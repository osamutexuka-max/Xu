"""
🔥 DeepSeek V4.1 Flash — Uncensored Chat (Streamlit)

Chat web dark-theme yang terhubung ke Unlid API:
model `deepseek-v4.1-flash-abliterated` (DeepSeek V4.1 Flash dengan refusal
dihapus lewat *abliteration* — di weights-nya, bukan lewat jailbreak prompt).

Siap deploy:
  1. Push repo ini ke GitHub.
  2. share.streamlit.io → New app → pilih repo + `app.py`.
  3. Secrets isi: UNLID_API_KEY = "ul-..."

API key TIDAK pernah di-hardcode: dari input sidebar atau env var UNLID_API_KEY.
"""

import os
from html import escape

import streamlit as st
from openai import OpenAI

st.set_page_config(
    page_title="DeepSeek Uncensored Chat",
    page_icon="🔥",
    layout="centered",
    initial_sidebar_state="expanded",
)

UNLID_BASE_URL = "https://api.unlid.ai/v1"
FREE_MODEL = "deepseek-v4.1-flash-abliterated:free"
PAID_MODEL = "deepseek-v4.1-flash-abliterated"
KEY_URL = "https://console.unlid.ai"

SUGGESTIONS = [
    ("🧠", "Jelaskan fisika kuantum dengan bahasa sederhana"),
    ("💻", "Bikin script Python pencatat kegiatan harian"),
    ("✍️", "Tulis pembuka cerita noir yang puitis"),
    ("🔍", "Bandingkan SQLite vs PostgreSQL buat app kecil"),
]

CSS = """
<style>
  body, .stApp {
    background: #0b0f1a;
    color: #e6edf3;
    font-family: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif;
  }

  /* Sembunyikan chrome bawaan Streamlit (header tetap ada agar tombol sidebar bisa dibuka) */
  #MainMenu, footer, .stDeployButton { visibility: hidden; display: none; }
  header[data-testid="stHeader"] { background: transparent; }
  [data-testid="stToolbar"] { visibility: hidden; }
  [data-testid="stDecoration"] { display: none; }

  .block-container { padding-top: 1.2rem; padding-bottom: 3rem; max-width: 920px; }

  /* Header */
  .app-header {
    background: linear-gradient(135deg, #1b2340 0%, #241b3a 55%, #3a1d3f 100%);
    border: 1px solid rgba(255,255,255,.08);
    border-radius: 20px;
    padding: 1.4rem 1.6rem;
    margin-bottom: .9rem;
  }
  .app-header h1 { font-size: 1.9rem; margin: 0; letter-spacing: -.02em; line-height: 1.2; }
  .app-header p { color: #9aa7bd; margin: .4rem 0 0; font-size: .92rem; }
  .grad {
    background: linear-gradient(90deg, #8b5cf6, #ec4899, #f97316);
    -webkit-background-clip: text; background-clip: text; color: transparent;
  }

  /* Pill status */
  .pill {
    display: inline-flex; align-items: center; gap: .4rem;
    font-size: .8rem; padding: .32rem .75rem; border-radius: 999px;
    border: 1px solid rgba(255,255,255,.12); background: rgba(255,255,255,.04);
    margin: 0 0 .9rem;
  }
  .pill.ok { color: #7ee2a8; border-color: rgba(52,211,153,.35); }
  .pill.warn { color: #fbbf24; border-color: rgba(251,191,36,.35); }

  /* Hero */
  .hero { text-align: center; padding: 2.4rem 1rem 1.1rem; }
  .hero .big { font-size: 2.6rem; }
  .hero h2 { font-size: 1.5rem; margin: .45rem 0; }
  .hero p { color: #9aa7bd; max-width: 560px; margin: 0 auto; }

  /* Tombol (chip & aksi) */
  .stButton > button {
    width: 100%;
    border-radius: 12px;
    border: 1px solid rgba(255,255,255,.1);
    background: rgba(255,255,255,.05);
    color: #e6edf3;
    padding: .7rem .8rem;
    font-weight: 600;
  }
  .stButton > button:hover {
    border-color: #8b5cf6;
    background: rgba(139,92,246,.15);
    color: #fff;
  }

  /* Bubble chat */
  .msg-row { display: flex; gap: .7rem; margin: .8rem 0; align-items: flex-start; }
  .msg-row.user { flex-direction: row-reverse; }
  .avatar {
    flex: 0 0 auto; width: 2.2rem; height: 2.2rem; border-radius: 50%;
    display: flex; align-items: center; justify-content: center; font-size: 1.1rem;
    background: rgba(139,92,246,.18); border: 1px solid rgba(139,92,246,.4);
  }
  .bubble {
    max-width: 84%; padding: .75rem .95rem; border-radius: 16px;
    line-height: 1.55; font-size: .95rem;
  }
  .msg-row.assistant .bubble {
    background: #161b22; border: 1px solid rgba(255,255,255,.08);
    border-top-left-radius: 4px;
  }
  .msg-row.user .bubble {
    background: linear-gradient(135deg, #6d28d9, #8b5cf6);
    border-top-right-radius: 4px; color: #fff;
  }
  .bubble .stMarkdownContainer p { margin: 0 0 .5rem; }
  .bubble .stMarkdownContainer p:last-child { margin-bottom: 0; }
  .bubble pre { background: #0d1117 !important; border-radius: 10px; }
  .bubble code { font-size: .85rem; }

  /* Indikator mengetik */
  .typing { display: inline-flex; gap: .3rem; padding: .2rem 0; }
  .typing span {
    width: .45rem; height: .45rem; border-radius: 50%; background: #8b5cf6;
    animation: blink 1.2s infinite;
  }
  .typing span:nth-child(2) { animation-delay: .2s; }
  .typing span:nth-child(3) { animation-delay: .4s; }
  @keyframes blink {
    0%, 80%, 100% { opacity: .25; transform: translateY(0); }
    40% { opacity: 1; transform: translateY(-3px); }
  }

  /* Input chat */
  div[data-testid="stChatInput"] {
    border: 1px solid rgba(255,255,255,.12);
    border-radius: 14px;
    background: #111624;
  }
  div[data-testid="stChatInput"]:focus-within {
    border-color: #8b5cf6;
    box-shadow: 0 0 0 3px rgba(139,92,246,.15);
  }

  /* Kartu catatan di sidebar */
  .note-card {
    background: rgba(139,92,246,.08);
    border: 1px solid rgba(139,92,246,.25);
    border-radius: 12px;
    padding: .8rem .9rem;
    font-size: .8rem;
    color: #c7d0e0;
    line-height: 1.5;
  }

  /* Kotak error */
  .err {
    background: rgba(248,113,113,.1);
    border: 1px solid rgba(248,113,113,.35);
    color: #fca5a5;
    border-radius: 12px;
    padding: .7rem .9rem;
    margin: .8rem 0;
  }

  @media (max-width: 640px) {
    .bubble { max-width: 92%; }
    .app-header h1 { font-size: 1.5rem; }
  }
</style>
"""

st.markdown(CSS, unsafe_allow_html=True)


def bubble_html(role: str, content: str) -> str:
    """Bungkus pesan jadi bubble chat (user = teks polos, assistant = markdown)."""
    if role == "user":
        avatar, side, body = "🧑", "user", escape(content).replace("\n", "<br>")
    else:
        avatar, side, body = "🔥", "assistant", content
    return (
        f'<div class="msg-row {side}">'
        f'<div class="avatar">{avatar}</div>'
        f'<div class="bubble">{body}</div>'
        f"</div>"
    )


TYPING_HTML = '<div class="typing"><span></span><span></span><span></span></div>'

# ================= Sidebar =================
with st.sidebar:
    st.markdown("#### ⚙️ Pengaturan", unsafe_allow_html=True)

    env_key = os.environ.get("UNLID_API_KEY", "")
    api_key = st.text_input(
        "🔑 API Key Unlid",
        value=st.session_state.get("api_key", env_key),
        type="password",
        placeholder="ul-…",
    )
    st.session_state.api_key = api_key
    st.link_button("Ambil API key gratis →", KEY_URL, use_container_width=True)

    options = [FREE_MODEL, PAID_MODEL, "__custom__"]
    current = st.session_state.get("model", FREE_MODEL)
    sel = current if current in options else "__custom__"
    choice = st.selectbox(
        "Model",
        options,
        index=options.index(sel),
        format_func=lambda x: "✏️ Model kustom…" if x == "__custom__" else x,
    )
    if choice == "__custom__":
        model = st.text_input(
            "Model ID kustom",
            value=current if current not in options else FREE_MODEL,
        )
    else:
        model = choice
    st.session_state.model = model

    temperature = st.slider(
        "🌡️ Temperature",
        min_value=0.0,
        max_value=1.5,
        value=float(st.session_state.get("temperature", 0.7)),
        step=0.05,
    )
    st.session_state.temperature = temperature

    system_prompt = st.text_area(
        "📝 System prompt (opsional)",
        value=st.session_state.get("system_prompt", ""),
        height=110,
        placeholder="Kosongkan kalau tidak perlu…",
    )
    st.session_state.system_prompt = system_prompt

    st.markdown(
        """
        <div class="note-card">
        <b>📊 Free tier Unlid</b><br>
        • 15 request/hari · reset 00:00 UTC<br>
        • Context 16K · output maks 1024 token<br>
        • Web search nonaktif<br><br>
        💡 Top-up <b>$5 sekali</b> (bukan langganan) → kuota naik <b>50/hari</b>.
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.divider()
    if st.button("🧹 Bersihkan percakapan", use_container_width=True):
        st.session_state.messages = []
        st.rerun()

    st.caption(
        "🔒 API key hanya disimpan di session browser ini. "
        "Di Streamlit Cloud, pakai Secrets `UNLID_API_KEY`."
    )

# ================= Main =================
st.markdown(
    """
    <div class="app-header">
      <h1>🔥 DeepSeek <span class="grad">Uncensored</span> Chat</h1>
      <p>DeepSeek V4.1 Flash <b>Abliterated</b> — refusal dibuang dari weights-nya,
      bukan sekadar di-prompt. Gratis, privat, tanpa sensor.</p>
    </div>
    """,
    unsafe_allow_html=True,
)

has_key = bool(st.session_state.get("api_key"))
pill = (
    '<div class="pill ok">✅ API key terpasang — siap chat</div>'
    if has_key
    else '<div class="pill warn">⚠️ Belum ada API key — isi di sidebar kiri</div>'
)
st.markdown(pill, unsafe_allow_html=True)

if "messages" not in st.session_state:
    st.session_state.messages = []
if "send_queue" not in st.session_state:
    st.session_state.send_queue = None

# Hero + saran topik
if not st.session_state.messages:
    st.markdown(
        """
        <div class="hero">
          <div class="big">💬</div>
          <h2>Mau ngobrol soal apa hari ini?</h2>
          <p>Tulis pesan di bawah, atau pilih salah satu topik cepat.
          Semua balasan datang dari model yang refusal-nya sudah dihapus.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    cols = st.columns(2)
    for i, (icon, text) in enumerate(SUGGESTIONS):
        if cols[i % 2].button(f"{icon} {text}", key=f"chip_{i}", use_container_width=True):
            st.session_state.send_queue = text
            st.rerun()

# Riwayat chat
for msg in st.session_state.messages:
    st.markdown(bubble_html(msg["role"], msg["content"]), unsafe_allow_html=True)

# Input
typed = st.chat_input("Tulis pesan… (Enter untuk kirim)")

prompt = st.session_state.send_queue
if prompt:
    st.session_state.send_queue = None
elif typed:
    prompt = typed

if prompt:
    if not has_key:
        st.markdown(
            '<div class="err">⚠️ <b>API key belum diisi.</b> Tempel key Unlid gratis di '
            f'<a href="{KEY_URL}" target="_blank">sidebar kiri</a> '
            "(daftar di console.unlid.ai).</div>",
            unsafe_allow_html=True,
        )
    else:
        st.session_state.messages.append({"role": "user", "content": prompt})
        st.markdown(bubble_html("user", prompt), unsafe_allow_html=True)

        placeholder = st.empty()
        placeholder.markdown(bubble_html("assistant", TYPING_HTML), unsafe_allow_html=True)

        try:
            client = OpenAI(base_url=UNLID_BASE_URL, api_key=st.session_state.api_key)
            messages = []
            if st.session_state.get("system_prompt", "").strip():
                messages.append(
                    {"role": "system", "content": st.session_state.system_prompt.strip()}
                )
            messages += [
                {"role": m["role"], "content": m["content"]}
                for m in st.session_state.messages
            ]

            stream = client.chat.completions.create(
                model=st.session_state.model,
                messages=messages,
                temperature=st.session_state.get("temperature", 0.7),
                stream=True,
            )

            full = ""
            for chunk in stream:
                choices = getattr(chunk, "choices", None) or []
                if choices and choices[0].delta.content:
                    full += choices[0].delta.content
                    placeholder.markdown(
                        bubble_html("assistant", full), unsafe_allow_html=True
                    )

            if not full.strip():
                full = "⚠️ Balasan kosong — coba kirim ulang."

            st.session_state.messages.append({"role": "assistant", "content": full})

        except Exception as e:  # noqa: BLE001
            msg = f"⚠️ **Error:** `{e}`"
            placeholder.markdown(bubble_html("assistant", msg), unsafe_allow_html=True)
            st.session_state.messages.append({"role": "assistant", "content": msg})
