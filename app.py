import streamlit as st
import os, re, io, traceback, tempfile, random, urllib.parse
import requests

st.set_page_config(page_title="Osamu Agent", page_icon="⚡", layout="centered")

for k, v in [("messages", None), ("last_report", ""), ("last_plot", None), ("last_image", None), ("last_audio", None), ("uploaded_text", ""), ("uploaded_image_bytes", None), ("uploaded_image_mime", None), ("uploaded_name", ""), ("logged_in", False), ("dark", False), ("show_upload", False)]:
    if k not in st.session_state:
        if k == "messages":
            st.session_state[k] = [{"role":"assistant","content":"Halo! Mau dibantu apa? Saya Osamu Agent. Bisa cari info, buat grafik, gambar, baca file, dan suara."}]
        else:
            st.session_state[k] = v

dark_mode = st.session_state.get("dark", False)
if dark_mode:
    st.markdown("""
    <style>
    .stApp { background-color: #0e1117; color: white; }
    .stMarkdown, .stText, p, h1, h2, h3 { color: white !important; }
    .welcome { background:#1e293b; padding:16px; border-radius:16px; text-align:center; font-size:18px; margin:10px 0; }
    .stButton button { background-color:#2563eb; color:white; border-radius:20px; }
    div[data-testid="stButton"] button { border-radius:20px; }
    </style>
    """, unsafe_allow_html=True)
else:
    st.markdown("""
    <style>
    .stApp { background-color: #f0f4ff; }
    .welcome { background:white; padding:16px; border-radius:16px; text-align:center; font-size:18px; margin:10px 0; box-shadow:0 2px 8px rgba(0,0,0,0.08); }
    .stButton button { background-color:#2563eb; color:white; border-radius:20px; }
    div[data-testid="stButton"] button { border-radius:20px; }
    </style>
    """, unsafe_allow_html=True)

api_key = None
app_password = None
try:
    api_key = st.secrets["GEMINI_API_KEY"]
except:
    pass
try:
    app_password = st.secrets["APP_PASSWORD"]
except:
    pass

if app_password and not st.session_state.get("logged_in"):
    st.warning("🔒 Aplikasi terkunci. Masukkan password.")
    pwd = st.text_input("Password", type="password")
    if st.button("Masuk"):
        if pwd == app_password:
            st.session_state.logged_in = True
            st.rerun()
        else:
            st.error("Password salah!")
    st.stop()

with st.sidebar:
    st.header("⚙️ Pengaturan")
    if not api_key:
        api_key = st.text_input("Gemini API Key", type="password")
    else:
        st.success("✅ API Key Otomatis Aktif!")
    pilihan = st.radio("Model AI:", ["Hemat (Cepat)", "Pintar (Teliti)"])
    model_name = "gemini-3.5-flash-lite" if pilihan.startswith("Hemat") else "gemini-3.5-flash"

# Header: ⚡ Osamu Agent  🌙  🗑️
col_t, col_d, col_x = st.columns([5, 1, 1])
with col_t:
    st.markdown("## ⚡ Osamu Agent")
with col_d:
    if st.button("🌙" if not dark_mode else "☀️", key="darkbtn"):
        st.session_state.dark = not dark_mode
        st.rerun()
with col_x:
    if st.button("🗑️", key="trashbtn"):
        st.session_state.messages = [{"role":"assistant","content":"Halo! Mau dibantu apa? Saya Osamu Agent."}]
        st.session_state.last_report = ""
        st.session_state.last_plot = None
        st.session_state.last_image = None
        st.session_state.last_audio = None
        st.session_state.uploaded_text = ""
        st.session_state.uploaded_image_bytes = None
        st.rerun()

st.markdown('<div class="welcome">Halo! Mau dibantu apa?</div>', unsafe_allow_html=True)

# Tombol cepat 2x2
c1, c2 = st.columns(2)
with c1:
    if st.button("🔍 Cari info", use_container_width=True):
        st.session_state.pending_prompt = "cari berita AI hari ini"
        st.rerun()
    if st.button("🎨 Gambar", use_container_width=True):
        st.session_state.pending_prompt = "buatkan gambar kucing astronot di bulan"
        st.rerun()
with c2:
    if st.button("📊 Grafik", use_container_width=True):
        st.session_state.pending_prompt = "buatkan grafik batang tingkat adopsi AI di 5 industri"
        st.rerun()
    if st.button("📄 File", use_container_width=True):
        st.session_state.show_upload = not st.session_state.get("show_upload", False)
        st.rerun()

def panggil_gemini(client, model, contents):
    try:
        return client.models.generate_content(model=model, contents=contents)
    except Exception as e:
        if model != "gemini-3.5-flash-lite" and ("404" in str(e) or "NOT_FOUND" in str(e)):
            return client.models.generate_content(model="gemini-3.5-flash-lite", contents=contents)
        raise e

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
    m = re.search(r"`{3}python(.*?)`{3}", text, re.S)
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

def buat_docx_bytes(text):
    import docx
    doc = docx.Document()
    doc.add_heading('Osamu Agent - Jawaban', 0)
    for line in text.split('\n'):
        s = line.strip()
        if not s: continue
        if s.startswith('# '): doc.add_heading(s[2:], 1)
        elif s.startswith('## '): doc.add_heading(s[3:], 2)
        elif s.startswith('- ') or s.startswith('* '): doc.add_paragraph(s[2:], style='List Bullet')
        else: doc.add_paragraph(s)
    buf = io.BytesIO(); doc.save(buf); buf.seek(0)
    return buf.read()

def buat_excel_bytes(text):
    from openpyxl import Workbook
    wb = Workbook(); ws = wb.active; ws.title = "Jawaban"
    rows = []
    for line in text.split('\n'):
        if '|' in line:
            cells = [c.strip() for c in line.strip().strip('|').split('|')]
            if all(set(c) <= set('-: ') for c in cells): continue
            rows.append(cells)
    if rows:
        for r in rows: ws.append(r)
    else:
        ws.append(["Isi Jawaban"])
        for line in text.split('\n'): ws.append([line])
    for col in ws.columns:
        ws.column_dimensions[col[0].column_letter].width = 30
    buf = io.BytesIO(); wb.save(buf); buf.seek(0)
    return buf.read()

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

# 📎 Upload File
if st.session_state.get("show_upload"):
    with st.expander("📎 Upload File (PDF, Word, Excel, TXT, Foto)", expanded=True):
        up = st.file_uploader("Pilih file dari HP", type=["pdf","txt","docx","xlsx","csv","png","jpg","jpeg"], key="uploader")
        if up:
            t, ib, mime = baca_file(up)
            st.session_state.uploaded_text = t
            st.session_state.uploaded_image_bytes = ib
            st.session_state.uploaded_image_mime = mime
            st.session_state.uploaded_name = up.name
            st.success(f"✅ File terbaca: {up.name}")
            if ib: st.image(ib, caption=up.name, width=200)
            elif t: st.text(t[:1000])

# Isi percakapan
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])
        if msg["role"] == "assistant" and msg["content"] == st.session_state.last_report:
            if st.session_state.last_plot:
                st.image(st.session_state.last_plot, caption="Grafik Python")
            if st.session_state.last_image:
                st.image(st.session_state.last_image, caption="Gambar AI")

if st.session_state.last_report:
    c1, c2, c3 = st.columns(3)
    with c1: st.download_button("📥 .MD", st.session_state.last_report, "jawaban.md")
    with c2: st.download_button("📥 .PDF", buat_pdf_bytes(st.session_state.last_report), "jawaban.pdf")
    with c3:
        if st.button("🔊 Suara"):
            with st.spinner("Membuat suara..."):
                st.session_state.last_audio = text_to_speech(st.session_state.last_report)
    c4, c5, c6 = st.columns(3)
    with c4: st.download_button("📥 .DOCX", buat_docx_bytes(st.session_state.last_report), "jawaban.docx")
    with c5: st.download_button("📥 .XLSX", buat_excel_bytes(st.session_state.last_report), "jawaban.xlsx")
    with c6:
        if st.session_state.last_image:
            st.download_button("🖼️ Gambar", st.session_state.last_image, "gambar.png", mime="image/png")
    if st.session_state.last_audio:
        st.audio(st.session_state.last_audio, format="audio/mp3")

# 🎤 Mic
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

text_input = st.chat_input("Ketik tugas...")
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
                web = cari_web(prompt)
                history = "\n".join([f"{m['role']}: {m['content'][:600]}" for m in st.session_state.messages[-7:-1]])
                file_ctx = st.session_state.uploaded_text[:6000] if st.session_state.uploaded_text else "Tidak ada file"
                full = f"Riwayat chat sebelumnya:\n{history}\n\nIsi file upload ({st.session_state.uploaded_name}):\n{file_ctx}\n\nPertanyaan baru: {prompt}\n\nHasil pencarian web:\n{web}\n\nJawab lengkap Bahasa Indonesia, ingat riwayat di atas. Jika ada file, jawab berdasarkan file. Jika perlu hitungan/grafik, sertakan kode Python dalam blok kode python."
                if st.session_state.uploaded_image_bytes:
                    try:
                        from google.genai import types
                        part = types.Part.from_bytes(data=st.session_state.uploaded_image_bytes, mime_type=st.session_state.uploaded_image_mime)
                        resp = panggil_gemini(client, model_name, [full, part])
                    except:
                        resp = panggil_gemini(client, model_name, full)
                else:
                    resp = panggil_gemini(client, model_name, full)
                jawaban = resp.text
                code = extract_code(jawaban)
                if code:
                    out, plot_bytes = run_python(code)
                    if out: jawaban += f"\n\nHasil Python:\n{out}\n"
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
