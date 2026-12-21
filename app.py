import streamlit as st
import os, re, io, traceback, tempfile

st.set_page_config(page_title="Manus Agent", page_icon="⚡", layout="centered")

st.markdown("""
<style>
.stApp { background-color: #f0f4ff; }
.stButton button { background-color: #2563eb; color: white; border-radius: 10px; }
</style>
""", unsafe_allow_html=True)

st.title("⚡ Manus Agent")
st.caption("Chat + Search + Python + Download + Suara")

# API Key Otomatis dari Secrets
api_key = None
try:
    api_key = st.secrets["GEMINI_API_KEY"]
    st.success("✅ API Key Otomatis Aktif!")
except:
    pass

with st.sidebar:
    st.header("Pengaturan")
    if not api_key:
        api_key = st.text_input("Gemini API Key", type="password", placeholder="Tempel kunci di sini...")
        st.caption("Atau isi Secrets biar otomatis")
    else:
        st.caption("API Key sudah otomatis dari Secrets")
    if st.button("🧹 Bersihkan Chat"):
        st.session_state.messages = []
        st.session_state.last_report = ""
        st.session_state.last_audio = None
        st.rerun()

if "messages" not in st.session_state:
    st.session_state.messages = [{"role":"assistant","content":"Halo! Saya Manus Agent. Ketik atau bicara tugas apa saja, saya bisa cari di internet, hitung pakai Python, dan buatkan file download + suara."}]
if "last_report" not in st.session_state:
    st.session_state.last_report = ""
if "last_plot" not in st.session_state:
    st.session_state.last_plot = None
if "last_audio" not in st.session_state:
    st.session_state.last_audio = None

def get_model(client):
    if st.session_state.get("model_ok"):
        return st.session_state.model_ok
    try:
        for m in client.models.list():
            name = m.name.replace("models/", "")
            if "gemini" in name and "flash" in name:
                st.session_state.model_ok = name
                return name
    except:
        pass
    st.session_state.model_ok = "gemini-2.5-flash"
    return "gemini-2.5-flash"

def cari_web(q):
    hasil = ""
    try:
        from ddgs import DDGS
        with DDGS() as ddgs:
            for r in ddgs.news(q, max_results=5, timelimit="m"):
                hasil += f"- {r.get('title','')} | {r.get('url','')}\n"
    except:
        pass
    if not hasil:
        try:
            from ddgs import DDGS
            with DDGS() as ddgs:
                for r in ddgs.text(q, max_results=5):
                    hasil += f"- {r.get('title','')} | {r.get('href','')}\n"
        except Exception as e:
            hasil = f"Search gagal: {e}"
    return hasil

def extract_code(text):
    m = re.search(r"```python(.*?)```", text, re.S)
    return m.group(1).strip() if m else None

def run_python(code):
    output = ""
    plot_bytes = None
    plot_path = "/tmp/plot.png"
    if os.path.exists(plot_path):
        os.remove(plot_path)
    try:
        old = os.getcwd()
        os.chdir("/tmp")
        buf = io.StringIO()
        import contextlib
        with contextlib.redirect_stdout(buf):
            exec(code, {})
        output = buf.getvalue()
        os.chdir(old)
        if os.path.exists(plot_path):
            with open(plot_path, "rb") as f:
                plot_bytes = f.read()
    except Exception:
        output = traceback.format_exc()
    return output, plot_bytes

def buat_pdf_bytes(text):
    from fpdf import FPDF
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Arial", size=11)
    clean = text.encode('latin-1', 'ignore').decode('latin-1')
    pdf.multi_cell(0, 8, clean)
    return bytes(pdf.output())

def text_to_speech(text):
    try:
        from gtts import gTTS
        clean = re.sub(r'[*#`_>\-]', '', text)[:900]
        tts = gTTS(text=clean, lang='id', slow=False)
        buf = io.BytesIO()
        tts.write_to_fp(buf)
        buf.seek(0)
        return buf.read()
    except Exception as e:
        st.error(f"Suara gagal: {e}")
        return None

# Tampilkan chat
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])
        if msg["role"] == "assistant" and st.session_state.last_plot and msg["content"] == st.session_state.last_report:
            st.image(st.session_state.last_plot, caption="Grafik Python")

# Tombol download + suara
if st.session_state.last_report:
    col1, col2, col3 = st.columns(3)
    with col1:
        st.download_button("📥 Download .MD", st.session_state.last_report, "jawaban.md")
    with col2:
        st.download_button("📥 Download .PDF", buat_pdf_bytes(st.session_state.last_report), "jawaban.pdf")
    with col3:
        if st.button("🔊 Buatkan Suara"):
            with st.spinner("Membuat suara..."):
                st.session_state.last_audio = text_to_speech(st.session_state.last_report)
    if st.session_state.last_audio:
        st.audio(st.session_state.last_audio, format="audio/mp3")

# Input Suara
if hasattr(st, "audio_input"):
    audio = st.audio_input("🎤 Ketuk mic untuk merekam, bicara, lalu berhenti")
    if audio:
        try:
            audio_bytes = audio.read() if hasattr(audio, "read") else bytes(audio)
            h = hash(audio_bytes)
            if st.session_state.get("last_audio_hash") != h:
                st.session_state.last_audio_hash = h
                with st.spinner("Mendengarkan..."):
                    import speech_recognition as sr
                    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
                        f.write(audio_bytes)
                        fname = f.name
                    r = sr.Recognizer()
                    with sr.AudioFile(fname) as source:
                        data = r.record(source)
                        text = r.recognize_google(data, language="id-ID")
                    st.session_state.pending_prompt = text
                    st.rerun()
        except Exception as e:
            st.error(f"Gagal dengar: {e}")

# Input Teks
prompt = None
if st.session_state.get("pending_prompt"):
    prompt = st.session_state.pop("pending_prompt")
    st.session_state.messages.append({"role":"user","content":prompt})

text_input = st.chat_input("Ketik tugas di sini lalu Enter...")
if text_input:
    prompt = text_input
    st.session_state.messages.append({"role":"user","content":prompt})

if prompt:
    if not api_key:
        st.error("Isi API Key dulu di sidebar kiri")
    else:
        with st.spinner("Step 1/4: Planning & Eksekusi... tunggu 30-60 detik"):
            try:
                from google import genai
                client = genai.Client(api_key=api_key)
                model = get_model(client)
                web = cari_web(prompt)
                full = f"Pertanyaan: {prompt}\n\nHasil pencarian web:\n{web}\n\nJawab lengkap dalam Bahasa Indonesia. Jika perlu hitungan/grafik, sertakan kode Python dalam blok ```python ... ```"
                resp = client.models.generate_content(model=model, contents=full)
                jawaban = resp.text
                code = extract_code(jawaban)
                if code:
                    out, plot_bytes = run_python(code)
                    if out:
                        jawaban += f"\n\n**Hasil Python:**\n```\n{out}\n```"
                    st.session_state.last_plot = plot_bytes
                else:
                    st.session_state.last_plot = None
                st.session_state.messages.append({"role":"assistant","content":jawaban})
                st.session_state.last_report = jawaban
                st.session_state.last_audio = None
                st.rerun()
            except Exception as e:
                st.error(str(e))
