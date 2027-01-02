"""
Uncensored Chat — tampilan sederhana dengan riwayat chat tersimpan di browser.

• Riwayat disimpan di localStorage browser masing-masing pengunjung,
  jadi chat tidak hilang saat halaman di-refresh.
• Pilih AI sendiri lewat menu di atas chat. Tidak ada pindah otomatis.

API key diambil dari Streamlit Secrets (atau env var):
  UNLID_API_KEY, INFERWAY_API_KEY
"""

import json
import os
import time
import uuid

import streamlit as st
from openai import DefaultHttpxClient, OpenAI
from streamlit_local_storage import LocalStorage

st.set_page_config(page_title="Uncensored Chat", page_icon="🔥", layout="centered")

PROVIDERS = [
    {
        # Free tier verifikasi email: 10 request/menit per akun, konteks 256K
        "name": "UncensoredLabs",
        "base_url": "https://uncensoredlabs.dev/v1",
        "secret": "UNCENSOREDLABS_API_KEY",
        "model": "deepseek-v4.1-flash-1214-abliterated",
        "max_tokens": 8192,
        "ctx_chars": 150000,
    },
    {
        "name": "Unlid",
        "base_url": "https://api.unlid.ai/v1",
        "secret": "UNLID_API_KEY",
        "model": "deepseek-v4.1-flash-abliterated:free",
        "max_tokens": 4096,  # konteks gratis hanya 16.384 token
        "ctx_chars": 20000,  # batas riwayat yang dikirim (kira-kira 8 ribu token)
    },
    {
        "name": "Malibu",
        "base_url": "https://api.malibu.tech/v1",
        "secret": "MALIBU_API_KEY",
        "model": "glm-5.3-flash-uncensored",
        "max_tokens": 2048,  # node komunitas lambat; batas streaming 180 detik
        "ctx_chars": 60000,
    },
    {
        # Tanpa daftar: tier anonim publik (20.000 request/hari per IP, 10 juta token/hari)
        "name": "FLM",
        "base_url": "https://flm.stonech.at/v1",
        "secret": "FLM_API_KEY",
        "key_default": "flm_anonymous",
        "model": "auto",
        "max_tokens": 8192,
        "ctx_chars": 100000,
    },
    {
        # Tanpa daftar: 10.000 request/hari per IP, tanpa key
        "name": "free-ai",
        "base_url": "https://api.freekeyaiapi.com/v1",
        "secret": "FREEAI_API_KEY",
        "key_default": "free",
        "model": "free-ai",
        "max_tokens": 8192,
        "ctx_chars": 60000,
    },
    {
        # Tanpa daftar: 10.000 request/hari per IP, 10 juta token/hari, tanpa key
        "name": "APIsFreeLLM",
        "base_url": "https://api.apisfreellm.com/v1",
        "secret": "APISFREELLM_API_KEY",
        "key_default": "free",
        "model": "free-ai",
        "max_tokens": 8192,
        "ctx_chars": 60000,
    },
    {
        "name": "Inferway",
        "base_url": "https://api.inferway.ai/v1",
        "secret": "INFERWAY_API_KEY",
        "model": "qwen/qwen4-35b-a3b-uncensored",
        "max_tokens": 16384,
        "ctx_chars": 200000,
    },
    {
        # Tanpa daftar: relawan AI Horde, lambat dan antreannya bisa panjang.
        # Dipakai paling akhir. max_tokens besar karena model ini sering "berpikir" dulu.
        "name": "AI Horde",
        "base_url": "https://oai.aihorde.net/v1",
        "secret": "AIHORDE_API_KEY",
        "key_default": "0000000000",
        "model": "koboldcpp/Qwen3.5-35B-A3B-heretic-v2",
        "max_tokens": 4096,
        "ctx_chars": 30000,
    },
    {
        # Tanpa key dan tanpa akun. Jatah 10 pesan/hari per IP, dibagi semua pengunjung.
        "name": "deRouter",
        "base_url": "https://api.derouter.app/v1",
        "secret": "DEROUTER_API_KEY",  # tidak dipakai; ada supaya _key_for tidak error
        "no_auth": True,  # server menolak header Authorization berisi teks sembarang
        "key_default": "tanpa-key",
        "model": "default",  # Gemma 4 31B Heretic
        "max_tokens": 1024,
        "ctx_chars": 20000,
    },
]
QUOTA_CODES = {402, 429}
SYSTEM_PROMPT = ""  # kosongkan jika tidak perlu instruksi khusus
STORE_KEY = "uncensored_chats_v1"
MAX_CHATS = 30
ACCENT = "#e2673f"

SUGGESTIONS = [
    ("🧠", "Jelaskan fisika kuantum dengan bahasa sederhana"),
    ("💻", "Bikin script Python pencatat kegiatan harian"),
    ("✍️", "Tulis pembuka cerita noir yang puitis"),
    ("🔍", "Bandingkan SQLite vs PostgreSQL untuk app kecil"),
]

CSS = """
<style>
  :root { --ink: #ffffff; --muted: #a8a8a8; --line: #3a3a3a; --soft: #2e2e2e; --accent: #e2673f; --panel: #232323; }

  #MainMenu, footer, .stDeployButton, [data-testid="stToolbar"],
  [data-testid="stDecoration"], [data-testid="stStatusWidget"],
  [data-testid="stSidebar"], [data-testid="collapsedControl"] { display: none !important; }
  header[data-testid="stHeader"] { background: transparent; }

  .block-container { max-width: 760px; padding-top: 1rem; padding-bottom: 7rem; }

  .topbar { display: flex; align-items: center; padding: .3rem 0 .8rem; }
  .brand { font-weight: 700; font-size: 1.1rem; color: var(--ink); letter-spacing: -.01em; }
  .brand .dot { color: var(--accent); margin-right: .15rem; }

  /* Tombol Riwayat (popover) jadi pil */
  div[data-testid="stPopover"] button {
    border-radius: 999px !important; border: 1px solid var(--line) !important;
    background: #fff !important; color: var(--ink) !important; font-weight: 600;
  }

  .hero { text-align: center; padding: 3.2rem 0 1.6rem; }
  .hero h1 { font-size: 2rem; font-weight: 700; color: var(--ink); margin: 0 0 .5rem; letter-spacing: -.02em; }
  .hero p { color: var(--muted); margin: 0; font-size: .98rem; }

  /* Saran topik: satu kolom, lebar sama */
  .stButton > button {
    width: 100%; text-align: left; justify-content: flex-start;
    border-radius: 14px !important; border: 1px solid var(--line) !important;
    background: #fff !important; color: var(--ink) !important;
    padding: .8rem 1rem !important; font-weight: 500; font-size: .93rem;
    min-height: 3rem; white-space: normal; line-height: 1.35;
    transition: background .15s, border-color .15s;
  }
  .stButton > button:hover { background: var(--soft) !important; border-color: #d4d4d4 !important; }
  .stButton > button:focus:not(:active) { box-shadow: none !important; }

  /* Ikon aksi di bawah balasan: tanpa kotak, kecil, abu-abu */
  [class*="st-key-act_"] button {
    width: auto !important; min-height: 0 !important; padding: .15rem .55rem !important;
    border: none !important; background: transparent !important; box-shadow: none !important;
    color: var(--muted) !important; font-size: .85rem !important; font-weight: 500 !important;
    text-align: center !important; justify-content: center !important;
  }
  [class*="st-key-act_"] button:hover { background: var(--soft) !important; color: var(--ink) !important; }

  /* Baris ikon & top bar tetap satu baris di HP (kolom tidak bertumpuk) */
  [data-testid="stHorizontalBlock"]:has(.topbar),
  [class*="st-key-act_"] [data-testid="stHorizontalBlock"] {
    flex-wrap: nowrap !important; align-items: center !important; gap: .3rem !important;
  }
  [data-testid="stHorizontalBlock"]:has(.topbar) [data-testid="stColumn"],
  [class*="st-key-act_"] [data-testid="stHorizontalBlock"] [data-testid="stColumn"] {
    width: auto !important; min-width: 0 !important; flex: 0 0 auto !important;
  }
  [data-testid="stHorizontalBlock"]:has(.topbar) [data-testid="stColumn"]:first-child {
    flex: 1 1 auto !important;
  }

  /* Kotak "respons terputus" */
  [class*="st-key-cut_"] [data-testid="stVerticalBlockBorderWrapper"] > div { border-radius: 14px; }
  [class*="st-key-cut_"] p { margin: 0; color: var(--ink); font-size: .92rem; }
  [class*="st-key-cut_"] button {
    width: 100% !important; min-height: 2.4rem !important; border-radius: 12px !important;
    font-weight: 600 !important; padding: .4rem .8rem !important;
  }

  [data-testid="stChatMessage"] { background: transparent; padding: .5rem 0; gap: .8rem; }
  [data-testid="stChatMessage"] p, [data-testid="stChatMessage"] li {
    color: var(--ink); line-height: 1.7; font-size: .98rem;
  }
  /* Pesan user: gelembung abu-abu di kanan */
  [data-testid="stChatMessage"]:has([data-testid="chatAvatarIcon-user"]) { flex-direction: row-reverse; }
  [data-testid="stChatMessage"]:has([data-testid="chatAvatarIcon-user"]) [data-testid="stMarkdownContainer"] {
    background: var(--soft); border-radius: 20px; padding: .6rem 1.05rem; max-width: 85%; margin-left: auto;
  }
  [data-testid="stChatMessage"] [data-testid="stAvatarIcon"] { background: var(--soft); }

  div[data-testid="stBottom"] > div { background: #fff; }
  /* Kotak input bulat seperti arena/uncutgpt */
  div[data-testid="stChatInput"] {
    border: 1px solid #dcdcdc; border-radius: 28px; min-height: 3.2rem;
    box-shadow: 0 8px 28px rgba(0,0,0,.07); background: #fff;
  }
  div[data-testid="stChatInput"]:focus-within { border-color: #a9a9a9; box-shadow: 0 8px 28px rgba(0,0,0,.11); }
  [data-testid="stChatInputSubmitButton"]:not(:disabled) {
    background: var(--accent) !important; color: #fff !important; border-radius: 50% !important;
  }

  .footnote { text-align: center; color: var(--muted); font-size: .8rem; margin-top: .6rem; }

  @media (max-width: 640px) {
    .hero h1 { font-size: 1.6rem; }
    .block-container { padding-left: 1rem; padding-right: 1rem; }
  }

  /* Gaya Maxim: latar gelap, menu & footer Streamlit disembunyikan */
  .stApp, [data-testid="stAppViewContainer"], [data-testid="stBottom"] > div,
  [data-testid="stBottom"], div[data-testid="stBottom"] > div { background: var(--panel) !important; }
  div[data-testid="stChatInput"] { background: #2e2e2e !important; border-color: #4a4a4a !important; }
  div[data-testid="stChatInput"] textarea { color: #fff !important; background: transparent !important; }
  div[data-testid="stPopoverBody"], div[data-baseweb="popover"] > div { background: #2e2e2e !important; color: #fff !important; }
  div[data-baseweb="select"] > div { background: #2e2e2e !important; border-color: #4a4a4a !important; color: #fff !important; }
  .stButton > button { background: #2e2e2e !important; color: #fff !important; border-color: #4a4a4a !important; }
  .stButton > button:hover { background: #3a3a3a !important; }
  [data-testid="stChatMessage"] p, [data-testid="stChatMessage"] li { color: #f0f0f0 !important; }
  [data-testid="stChatMessage"]:has([data-testid="chatAvatarIcon-user"]) [data-testid="stMarkdownContainer"] { background: #3a3a3a !important; }
  #MainMenu, footer, [data-testid="stToolbar"], [data-testid="stDecoration"], .stDeployButton { visibility: hidden; display: none !important; }
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)


# ---------- Kunci API ----------
def _key_for(provider: dict) -> str:
    name = provider["secret"]
    try:
        value = st.secrets.get(name, "")
    except Exception:  # noqa: BLE001 - tidak ada secrets.toml saat lokal
        value = ""
    return (value or os.environ.get(name, "") or provider.get("key_default", "")).strip()


ACTIVE = [(p, k) for p, k in ((p, _key_for(p)) for p in PROVIDERS) if k]


# ---------- Penyimpanan riwayat (localStorage browser) ----------
ls = LocalStorage(key="ls_init")


def _new_chat() -> dict:
    return {"id": uuid.uuid4().hex[:8], "title": "Chat baru", "messages": [], "updated": time.time()}


if "chats" not in st.session_state:
    raw = ls.getItem(STORE_KEY)
    data = {}
    if raw:
        try:
            data = json.loads(raw) if isinstance(raw, str) else raw
        except Exception:  # noqa: BLE001
            data = {}
    chats = [c for c in data.get("chats", []) if isinstance(c, dict) and "id" in c]
    if not chats:
        chats = [_new_chat()]
    active = data.get("active")
    if not any(c["id"] == active for c in chats):
        active = chats[0]["id"]
    st.session_state.chats = chats
    st.session_state.active = active

st.session_state.setdefault("pending", None)


def _current() -> dict:
    for c in st.session_state.chats:
        if c["id"] == st.session_state.active:
            return c
    st.session_state.active = st.session_state.chats[0]["id"]
    return st.session_state.chats[0]


def _save() -> None:
    payload = {
        "active": st.session_state.active,
        "chats": st.session_state.chats[:MAX_CHATS],
    }
    # Kunci harus unik per panggilan: satu run bisa menyimpan beberapa kali
    ls.setItem(STORE_KEY, json.dumps(payload, ensure_ascii=False), key=f"save_{uuid.uuid4().hex[:8]}")


# ---------- Callback ----------
def _queue(text: str) -> None:
    st.session_state.pending = text


def _new_chat_cb() -> None:
    # Chat kosong yang sudah ada dipakai ulang, supaya tidak menumpuk
    empty = next((c for c in st.session_state.chats if not c["messages"]), None)
    if empty:
        st.session_state.active = empty["id"]
    else:
        chat = _new_chat()
        st.session_state.chats.insert(0, chat)
        st.session_state.active = chat["id"]
    _save()


def _open_cb(chat_id: str) -> None:
    st.session_state.active = chat_id
    _save()


def _delete_cb() -> None:
    chats = [c for c in st.session_state.chats if c["id"] != st.session_state.active]
    if not chats:
        chats = [_new_chat()]
    st.session_state.chats = chats
    st.session_state.active = chats[0]["id"]
    _save()


def _retry_cb() -> None:
    """Buang jawaban terakhir (yang terputus/ingin diulang) lalu kirim ulang pertanyaannya."""
    chat = _current()
    if chat["messages"] and chat["messages"][-1]["role"] == "assistant":
        chat["messages"].pop()
    if chat["messages"] and chat["messages"][-1]["role"] == "user":
        st.session_state.pending = chat["messages"].pop()["content"]
    _save()


def _chat_markdown(c: dict) -> str:
    lines = [f"# {c['title']}", ""]
    for m in c["messages"]:
        who = "Kamu" if m["role"] == "user" else "Model"
        if m.get("via"):
            who += f" ({m['via']})"
        lines += [f"## {who}", "", m["content"], ""]
    return "\n".join(lines)


def _is_cut(m: dict) -> bool:
    """Jawaban yang terputus: stream berhenti di tengah, atau halaman di-refresh saat menulis."""
    if m["role"] != "assistant":
        return False
    if m.get("cut"):
        return True
    return bool(m["content"]) and not m.get("via") and not m["content"].startswith("⚠️")


def _render_meta(msg: dict, idx: int, is_last: bool) -> None:
    """Catatan, ikon aksi (salin/ulangi), atau kotak 'respons terputus' di bawah balasan."""
    for note in msg.get("notes", []):
        st.caption(note)

    if _is_cut(msg):
        with st.container(key=f"cut_{idx}", border=True):
            c1, c2 = st.columns([3, 2], vertical_alignment="center")
            with c1:
                st.markdown("ⓘ Respons ini terputus. Teks yang tersimpan masih ada.")
            with c2:
                st.button("Coba lagi", key=f"retry_{idx}", on_click=_retry_cb,
                          disabled=not ACTIVE or not is_last)
        return

    if msg.get("via"):
        with st.container(key=f"act_{idx}"):
            c1, c2, _ = st.columns([1.3, 1.3, 3])
            with c1:
                with st.popover("📋 Salin"):
                    st.code(msg["content"], language=None, wrap_lines=True)
            if is_last:
                with c2:
                    st.button("🔄 Ulangi", key=f"retry_{idx}", on_click=_retry_cb,
                              type="tertiary", disabled=not ACTIVE)
        st.caption(f"Dijawab oleh {msg['via']}")


# ---------- Top bar ----------
chat = _current()
col_brand, col_new, col_hist = st.columns([6, 1.2, 2], vertical_alignment="center")
with col_brand:
    st.markdown('<div class="topbar"><span class="brand"><span class="dot">●</span>Uncensored Chat</span></div>',
                unsafe_allow_html=True)
with col_new:
    st.button("✏️", key="new_chat_top", on_click=_new_chat_cb, type="tertiary", help="Chat baru")
with col_hist:
    with st.popover("🕘 Riwayat", use_container_width=True):
        st.button("➕ Chat baru", on_click=_new_chat_cb, use_container_width=True)
        st.caption("Riwayat")
        for c in st.session_state.chats:
            marker = "● " if c["id"] == chat["id"] else ""
            st.button(
                f"{marker}{c['title']}",
                key=f"open_{c['id']}",
                on_click=_open_cb,
                args=(c["id"],),
                use_container_width=True,
            )
        if chat["messages"]:
            st.download_button(
                "⬇️ Unduh chat ini (.md)",
                data=_chat_markdown(chat),
                file_name=f"chat-{chat['id']}.md",
                mime="text/markdown",
                use_container_width=True,
                key="dl_chat",
            )
        if len(st.session_state.chats) > 1 or chat["messages"]:
            st.button("🗑 Hapus chat ini", on_click=_delete_cb, use_container_width=True)

# ---------- Input ----------
typed = st.chat_input("Tanyakan apa saja…", disabled=not ACTIVE)
prompt = st.session_state.pending or typed
st.session_state.pending = None

# ---------- Layar awal ----------
if not chat["messages"] and not prompt:
    st.markdown(
        '<div class="hero"><h1>Apa yang ingin kamu tanyakan?</h1>'
        "<p>Pilih salah satu topik, atau ketik pertanyaanmu di bawah.</p></div>",
        unsafe_allow_html=True,
    )
    # Catatan untuk pemilik app: hanya muncul kalau URL diberi ?dev=1
    if not ACTIVE and st.query_params.get("dev"):
        st.info("Belum ada API key. Tambahkan `UNLID_API_KEY` atau `INFERWAY_API_KEY` di Secrets.")
    for i, (icon, text) in enumerate(SUGGESTIONS):
        st.button(f"{icon}  {text}", key=f"chip_{i}", on_click=_queue, args=(text,),
                  disabled=not ACTIVE)

# ---------- Riwayat chat aktif ----------
for idx, msg in enumerate(chat["messages"]):
    if msg["role"] == "user":
        with st.chat_message("user", avatar="🧑"):
            st.markdown(msg["content"])
    else:
        with st.chat_message("assistant", avatar="🔥"):
            st.markdown(msg["content"])
            _render_meta(msg, idx, is_last=(idx == len(chat["messages"]) - 1))


def _payload(max_chars: int) -> list:
    """Riwayat terbaru yang muat dalam batas karakter provider. Pesan terakhir selalu ikut."""
    msgs = [
        m for m in chat["messages"]
        if m["content"] and not m["content"].startswith("⚠️") and not _is_cut(m)
    ]
    picked, total = [], 0
    for m in reversed(msgs):
        total += len(m["content"])
        if picked and total > max_chars:
            break
        picked.append({"role": m["role"], "content": m["content"]})
    picked.reverse()
    if SYSTEM_PROMPT.strip():
        picked.insert(0, {"role": "system", "content": SYSTEM_PROMPT.strip()})
    return picked


# ---------- Kirim ke provider ----------
if prompt and ACTIVE:
    SEL = [(p, k) for p, k in ACTIVE if p["name"] == st.session_state.get("picked")] or ACTIVE[:1]
    if not chat["messages"]:
        chat["title"] = prompt[:40] + ("…" if len(prompt) > 40 else "")
    chat["messages"].append({"role": "user", "content": prompt})
    chat["updated"] = time.time()
    _save()  # pesan user langsung tersimpan, sebelum jawaban mulai
    with st.chat_message("user", avatar="🧑"):
        st.markdown(prompt)

    # Jawaban ditambahkan ke riwayat sejak awal lalu diisi bertahap,
    # supaya teks tidak hilang kalau stream putus atau halaman dijalankan ulang.
    answer = {"role": "assistant", "content": "", "via": None, "notes": []}
    chat["messages"].append(answer)
    try:
        with st.chat_message("assistant", avatar="🔥"):
            placeholder = st.empty()
            finish, saw_reasoning = None, False
            last_save = 0.0
            errors = []
            done = False
            for provider, key in SEL:
                for attempt in range(3):
                    answer["content"], answer["via"] = "", None
                    finish, saw_reasoning = None, False
                    try:
                        # max_retries=0: pindah provider diatur di sini, bukan oleh retry bawaan SDK
                        http = None
                        if provider.get("no_auth"):
                            def _strip_auth(req):
                                if "authorization" in req.headers:
                                    del req.headers["authorization"]
                            http = DefaultHttpxClient(event_hooks={"request": [_strip_auth]})
                        client = OpenAI(base_url=provider["base_url"], api_key=key,
                                        max_retries=0, timeout=provider.get("timeout", 60.0),
                                        http_client=http)
                        stream = client.chat.completions.create(
                            model=provider["model"],
                            messages=_payload(provider["ctx_chars"]),
                            temperature=0.7,
                            max_tokens=provider["max_tokens"],
                            stream=True,
                        )
                        for part in stream:
                            if not part.choices:
                                continue
                            choice = part.choices[0]
                            if choice.finish_reason:
                                finish = choice.finish_reason
                            if getattr(choice.delta, "reasoning_content", None):
                                saw_reasoning = True
                            if choice.delta.content:
                                answer["content"] += choice.delta.content
                                placeholder.markdown(answer["content"] + " ▌")
                                # simpan jawaban sebagian berkala, supaya tetap ada
                                # kalau halaman di-refresh atau koneksi terputus
                                if time.time() - last_save > 2:
                                    _save()
                                    last_save = time.time()
                        answer["via"] = provider["name"]
                        done = True
                        break  # sukses
                    except Exception as e:  # noqa: BLE001
                        if answer["content"]:
                            # Sudah ada teks: disimpan dan ditandai terputus (tidak diganti provider lain)
                            errors.append(f"{provider['name']}: {str(e)[:160]}")
                            answer["via"] = provider["name"]
                            answer["cut"] = True
                            done = True
                            break
                        # Sibuk sementara (503 / 429 "temporarily"): coba lagi provider yang sama setelah jeda
                        status = getattr(e, "status_code", None)
                        msg = str(e).lower()
                        busy = status == 503 or (status == 429 and "temporar" in msg)
                        if busy and attempt < 2:
                            time.sleep(3)
                            continue
                        errors.append(f"{provider['name']}: {str(e)[:160]}")
                        break  # kuota/key/server bermasalah: pindah ke provider berikutnya
                if done:
                    break
            if not answer.get("via") and not answer.get("cut"):
                answer["content"] = "⚠️ AI yang dipilih gagal atau kuota habis.\n\n" + "\n".join(
                    f"- {x}" for x in errors
                ) + "\n\nPilih AI lain di atas lalu coba lagi. Kuota gratis reset pukul 00:00 UTC."

            if finish == "length":
                answer["notes"].append(
                    "⚠️ Jawaban terpotong karena batas panjang output. Minta lanjutannya, atau pilih AI lain."
                )
            if not answer["content"] and saw_reasoning:
                answer["notes"].append(
                    "⚠️ Model hanya sempat berpikir, jawaban belum keluar sebelum batas output habis."
                )

            placeholder.markdown(answer["content"] or "_(balasan kosong, coba kirim ulang)_")
            _render_meta(answer, len(chat["messages"]) - 1, is_last=True)
    finally:
        _save()

# ---------- Pilih AI (manual), dekat catatan kaki ----------
if ACTIVE:
    st.selectbox(
        "Pilih AI",
        options=[p["name"] for p, _ in ACTIVE],
        key="picked",
        label_visibility="collapsed",
        format_func=lambda n: f"🤖 {n}",
    )

st.markdown('<div class="footnote">Jawaban dari model AI bisa keliru. Cek ulang info penting.</div>',
            unsafe_allow_html=True)
