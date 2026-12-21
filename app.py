import streamlit as st
import os, re, io, traceback, tempfile, random, urllib.parse
import requests

st.set_page_config(page_title="Manus Agent", page_icon="⚡", layout="centered")
st.markdown("""
<style>
.stApp { background-color: #f0f4ff; }
.stButton button { background-color: #2563eb; color: white; border-radius: 10px; }
</style>
""", unsafe_allow_html=True)

st.title("⚡ Manus Agent")
st.caption("Chat + Search + Python + Download + Suara + Upload + Gambar")

api_key = None
try:
    api_key = st.secrets["GEMINI_API_KEY"]
    st.success("✅ API Key Otomatis Aktif!")
except:
    pass

with st.sidebar:
    st.header("Pengaturan")
    if not api_key:
        api_key = st.text_input("Gemini API Key", type="password")
    if st.button("🧹 Bersihkan Chat"):
        st.session_state.messages = []
        st.session_state.last_report = ""
        st.session_state.last_plot = None
        st.session_state.last_image = None
        st.session_state.last_audio = None
        st.session_state.uploaded_text = ""
        st.session_state.uploaded_image_bytes = None
        st.rerun()

if "messages" not in st.session_state:
    st.session_state.messages = [{"role":"assistant","content":"Halo! Saya Manus Agent. Saya sekarang ingat chat, bisa baca file upload, dan bisa buatkan gambar. Coba ketik, ngomong, atau upload file."}]
if "last_report" not in st.session_state: st.session_state.last_report = ""
if "last_plot" not in st.session_state: st.session_state.last_plot = None
if "last_image" not in st.session_state: st.session_state.last_image = None
if "last_audio" not in st.session_state: st.session_state.last_audio = None
if "uploaded_text" not in st.session_state: st.session_state.uploaded_text = ""
if "uploaded_image_bytes" not in st.session_state: st.session_state.uploaded_image_bytes = None
if "uploaded_image_mime" not in st.session_state: st.session_state.uploaded_image_mime = None
if "uploaded_name" not in st.session_state: st.session_state.uploaded_name = ""

def get_model(client):
    return "gemini-3.5-flash-lite"

def cari_web(q):
    hasil = ""
    try:
        from ddgs import DDGS
        with DDGS() as ddgs:
            for r in ddgs.news(q, max_results=5, timelimit="m"):
                hasil += f"- {r.get('title','')} | {r.get('url','')}\n"
    except: pass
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
    output = ""; plot_bytes = None; plot_path = "/tmp/plot.png"
    if os.path.exists(plot_path): os.remove(plot_path)
    try:
        old = os.getcwd(); os.chdir("/tmp")
        buf = io.StringIO()
        import contextlib, matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        plt.close("all")
        with contextlib.redirect_stdout(buf):
            exec(code, {})
        output = buf.getvalue()
        if not os.path.exists(plot_path):
            plt.savefig(plot_path, bbox_inches="tight")
        os.chdir(old)
        if os.path.exists(plot_path):
            with open(plot_path, "rb") as f: plot_bytes = f.read()
        plt.close("all")
    except Exception:
        output = traceback.format_exc()
    return output, plot_bytes

def buat_pdf_bytes(text):
    from fpdf import FPDF
    pdf = FPDF(); pdf.add_page(); pdf.set_font("Arial", size=11)
    clean = text.encode('latin-1', 'ignore').decode('latin-1')
    pdf.multi_cell(0, 8, clean)
    return bytes(pdf.output())

def text_to_speech(text):
    try:
        from gtts import gTTS
        clean = re.sub(r'[*#`_>\-]', '', text)[:900]
        tts = gTTS(text=clean, lang='id', slow=False)
        buf = io.BytesIO(); tts.write_to_fp(buf); buf.seek(0)
        return buf.read()
    except Exception as e:
        st.error(f"Suara gagal: {e}"); return None

def baca_file(uploaded):
    name = uploaded.name.lower()
    uploaded.seek(0)
    data = uploaded.read()
    text = ""; img_bytes = None; mime = None
    try:
        if name.endswith((".png",".jpg",".jpeg")):
            img_bytes = data
            mime = "image/png" if name.endswith(".png") else "image/jpeg"
            text = "[Foto terupload, akan dianalisis visual]"
        elif name.endswith((".txt",".csv")):
            text = data.decode("utf-8", errors="ignore")[:8000]
        elif name.endswith(".pdf"):
            from PyPDF2 import PdfReader
            reader = PdfReader(io.BytesIO(data))
            for p in reader.pages[:10]:
                text += (p.extract_text() or "") + "\n"
            text = text[:8000]
        elif name.endswith(".docx"):
            import docx
            doc = docx.Document(io.BytesIO(data))
            text = "\n".join([p.text for p in doc.paragraphs])[:8000]
        elif name.endswith(".xlsx"):
            import pandas as pd
            df = pd.read_excel(io.BytesIO(data), nrows=50)
            text = df.to_string()[:8000]
    except Exception as e:
        text = f"Gagal baca file: {e}"
    return text, img_bytes, mime

def is_minta_gambar(p):
    p = p.lower()
    return any(k in p for k in ["buatkan gambar","buat gambar","generate gambar","gambar","lukis","ilustrasi","gambarkan","draw","image of"])

def buat_gambar(prompt_text):
    subject = prompt_text
    for k in ["buatkan gambar","buat gambar","generate gambar","tolong buatkan","tolong buat","gambar","lukis","ilustrasi","gambarkan"]:
        subject = re.sub(k, "", subject, flags=re.I)
    subject = subject.strip() or prompt_text
    q = urllib.parse.quote(subject)
    url = f"https://image.pollinations.ai/prompt/{q}?width=1024&height=1024&seed={random.randint(1,99999)}&nologo=true"
    r = requests.get(url, timeout=60)
    r.raise_for_status()
    return r.content

# Upload File
with st.expander("📁 Upload File (PDF, Word, Excel, TXT, Foto)"):
    up = st.file_uploader("Pilih file dari HP", type=["pdf","txt","docx","xlsx","csv","png","jpg","jpeg"], key="uploader")
    if up:
        t, ib, mime = baca_file(up)
        st.session_state.uploaded_text = t
        st.session_state.uploaded_image_bytes = ib
        st.session_state.uploaded_image_mime = mime
        st.session_state.uploaded_name = up.name
        st.success(f"✅ File terbaca: {up.name}")
        if ib:
            st.image(ib, caption=up.name, width=200)
        elif t:
            st.text(t[:1000])

# Tampilkan chat
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])
        if msg["role"] == "assistant" and msg["content"] == st.session_state.last_report:
            if st.session_state.last_plot:
                st.image(st.session_state.last_plot, caption="Grafik Python")
            if st.session_state.last_image:
                st.image(st.session_state.last_image, caption="Gambar AI")

if st.session_state.last_report:
    c1, c2, c3, c4 = st.columns(4)
    with c1: st.download_button("📥 .MD", st.session_state.last_report, "jawaban.md")
    with c2: st.download_button("📥 .PDF", buat_pdf_bytes(st.session_state.last_report), "jawaban.pdf")
    with c3:
        if st.button("🔊 Suara"):
            with st.spinner("Membuat suara..."):
                st.session_state.last_audio = text_to_speech(st.session_state.last_report)
    with c4:
        if st.session_state.last_image:
            st.download_button("🖼️ Gambar", st.session_state.last_image, "gambar.png", mime="image/png")
    if st.session_state.last_audio:
        st.audio(st.session_state.last_audio, format="audio/mp3")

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
                        f.write(audio_bytes); fname = f.name
                    r = sr.Recognizer()
                    with sr.AudioFile(fname) as source:
                        data = r.record(source)
                        text = r.recognize_google(data, language="id-ID")
                    st.session_state.pending_prompt = text
                    st.rerun()
        except Exception as e:
            st.error(f"Gagal dengar: {e}")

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
        st.error("Isi API Key dulu")
    elif is_minta_gambar(prompt):
        with st.spinner("🎨 Membuat gambar... tunggu 20 detik"):
            try:
                img = buat_gambar(prompt)
                jawaban = f"Berikut gambar untuk: **{prompt}**"
                st.session_state.last_image = img
                st.session_state.last_plot = None
                st.session_state.messages.append({"role":"assistant","content":jawaban})
                st.session_state.last_report = jawaban
                st.session_state.last_audio = None
                st.rerun()
            except Exception as e:
                st.error(f"Gambar gagal: {e}")
    else:
        with st.spinner("Step 1/4: Planning & Eksekusi... tunggu 30-60 detik"):
            try:
                from google import genai
                client = genai.Client(api_key=api_key)
                model = get_model(client)
                web = cari_web(prompt)
                # 1. Ingatan Chat: ambil 6 chat terakhir
                history = "\n".join([f"{m['role']}: {m['content'][:600]}" for m in st.session_state.messages[-7:-1]])
                file_ctx = st.session_state.uploaded_text[:6000] if st.session_state.uploaded_text else "Tidak ada file"
                full = f"Riwayat chat sebelumnya:\n{history}\n\nIsi file upload ({st.session_state.uploaded_name}):\n{file_ctx}\n\nPertanyaan baru: {prompt}\n\nHasil pencarian web:\n{web}\n\nJawab lengkap Bahasa Indonesia, ingat riwayat di atas. Jika ada file, jawab berdasarkan file. Jika perlu hitungan/grafik, sertakan kode Python dalam blok ```python ... ```"
                # Jika ada foto, kirim visual juga
                if st.session_state.uploaded_image_bytes:
                    try:
                        from google.genai import types
                        part = types.Part.from_bytes(data=st.session_state.uploaded_image_bytes, mime_type=st.session_state.uploaded_image_mime)
                        resp = client.models.generate_content(model=model, contents=[full, part])
                    except:
                        resp = client.models.generate_content(model=model, contents=full)
                else:
                    resp = client.models.generate_content(model=model, contents=full)
                jawaban = resp.text
                code = extract_code(jawaban)
                if code:
                    out, plot_bytes = run_python(code)
                    if out: jawaban += f"\n\n**Hasil Python:**\n```\n{out}\n```"
                    st.session_state.last_plot = plot_bytes
                else:
                    st.session_state.last_plot = None
                st.session_state.last_image = None
                st.session_state.messages.append({"role":"assistant","content":jawaban})
                st.session_state.last_report = jawaban
                st.session_state.last_audio = None
                st.rerun()
            except Exception as e:
                st.error(str(e))
