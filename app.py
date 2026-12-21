import os, io, contextlib, datetime, re
import streamlit as st
import matplotlib
matplotlib.use('Agg')
from google import genai
from duckduckgo_search import DDGS
from fpdf import FPDF

st.set_page_config(page_title="Manus Agent", page_icon="⚡")
st.title("⚡ Manus Agent Chat")
st.caption("Chat + Search + Python + Download")

MODEL_OK = {"nama": None}

def daftar_model(client):
    cadangan = ["gemini-3.5-flash", "gemini-3.5-flash-lite", "gemini-3.8-flash", "gemini-3.8-flash-lite"]
    try:
        resp = client.models.list()
        models_iter = getattr(resp, "models", resp)
        hasil = []
        for m in models_iter:
            nama = getattr(m, "name", str(m)).replace("models/", "")
            if "gemini" in nama and "flash" in nama:
                hasil.append(nama)
        return hasil or cadangan
    except Exception:
        return cadangan

def tanya(client, prompt):
    urutan = daftar_model(client)
    if MODEL_OK["nama"] in urutan:
        urutan.remove(MODEL_OK["nama"])
        urutan.insert(0, MODEL_OK["nama"])
    err = None
    for m in urutan:
        try:
            r = client.models.generate_content(model=m, contents=prompt)
            if r and r.text:
                MODEL_OK["nama"] = m
                return r.text.strip()
        except Exception as e:
            err = e
            continue
    raise Exception(f"Semua model gagal. Error: {err}")

def cari(query):
    hasil = []
    try:
        hasil = DDGS().news(query, max_results=5, timelimit="w") or []
    except Exception:
        pass
    if not hasil:
        try:
            hasil = DDGS().text(query, max_results=5) or []
        except Exception:
            pass
    teks = ""
    for r in hasil:
        teks += f"- {r.get('title','')}\n  {r.get('url') or r.get('href','')}\n  {r.get('body','')}\n\n"
    return teks or "(tidak ada hasil)"

def run_python(code):
    for p in ["/tmp/plot.png", "plot.png"]:
        try:
            if os.path.exists(p): os.remove(p)
        except: pass
    buffer = io.StringIO()
    try:
        os.chdir("/tmp")
        with contextlib.redirect_stdout(buffer):
            exec(code, {})
        out = buffer.getvalue().strip()
        return out or "Kode jalan, tidak ada output teks."
    except Exception as e:
        return f"Error Python: {e}"

def buat_pdf_bytes(teks):
    try:
        pdf = FPDF()
        pdf.add_page()
        pdf.set_auto_page_break(auto=True, margin=15)
        pdf.set_font("Arial", size=11)
        clean = teks.encode("latin-1","ignore").decode("latin-1").replace("**","").replace("#","")
        for line in clean.split("\n"):
            if line.strip()=="": pdf.ln(4)
            else: pdf.multi_cell(0,8,line)
        return bytes(pdf.output())
    except Exception as e:
        print(e)
        return None

def extract_code(text):
    if not text or text.strip().upper().startswith("TIDAK"):
        return ""
    m = re.search(r"```(?:python)?\s*(.*?)```", text, re.S|re.I)
    return m.group(1).strip() if m else text.strip()

with st.sidebar:
    st.header("Pengaturan")
    api_key = st.text_input("Gemini API Key", type="password", placeholder="AIzaSy...")
    st.info("Gratis di aistudio.google.com/apikey")
    if st.button("Bersihkan Chat"):
        st.session_state.messages = []
        st.session_state.last_report = None
        st.rerun()

if "messages" not in st.session_state:
    st.session_state.messages = [{"role":"assistant","content":"Halo! Saya Manus Agent. Ketik tugas apa saja, saya bisa cari di internet, hitung pakai Python, dan buatkan file download."}]
if "last_report" not in st.session_state:
    st.session_state.last_report = None
if "last_pdf" not in st.session_state:
    st.session_state.last_pdf = None
if "last_plot" not in st.session_state:
    st.session_state.last_plot = None

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

if st.session_state.last_report:
    st.subheader("📥 Download Laporan Terakhir")
    c1, c2 = st.columns(2)
    c1.download_button("Download .MD", data=st.session_state.last_report, file_name="laporan.md")
    if st.session_state.last_pdf:
        c2.download_button("Download .PDF", data=st.session_state.last_pdf, file_name="laporan.pdf")
    if st.session_state.last_plot:
        st.image(st.session_state.last_plot, caption="Grafik Python")

prompt = st.chat_input("Ketik tugas di sini lalu Enter...")
if prompt:
    if not api_key.strip():
        st.error("Isi Gemini API Key dulu di menu kiri atas (tombol ☰)")
    else:
        st.session_state.messages.append({"role":"user","content":prompt})
        with st.spinner("Step 1/4: Planning & Eksekusi... tunggu 30-60 detik"):
            try:
                client = genai.Client(api_key=api_key.strip())
                hist_text = "\n".join([f"{m['role']}: {m['content'][:250]}" for m in st.session_state.messages[-6:]])
                tanggal = datetime.date.today().strftime("%d %B %Y")

                plan_search = tanya(client, f"Hari ini {tanggal}.\nTugas user: {prompt}\nKonteks:\n{hist_text}\n\nBuat maksimal 2 kata kunci pencarian web spesifik dalam Bahasa Inggris. Jika tidak perlu internet, jawab hanya TIDAK. Satu per baris, tanpa nomor.")
                queries = [] if ("TIDAK" in plan_search.upper() and len(plan_search) < 20) else [k.strip("-*• ").strip() for k in plan_search.split("\n") if k.strip()][:2]

                plan_py = tanya(client, f"Tugas user: {prompt}\nApakah butuh Python untuk hitung/olah data/grafik? Jika tidak, jawab hanya TIDAK. Jika ya, tulis HANYA kode Python lengkap yang print hasilnya. Jika buat grafik, gunakan matplotlib dan simpan plt.savefig('/tmp/plot.png'). Tanpa penjelasan.")
                code = extract_code(plan_py)

                data_web = ""
                for q in queries:
                    data_web += f"\n### Pencarian: {q}\n{cari(q)}\n"

                hasil_py = ""
                plot_bytes = None
                if code:
                    hasil_py = run_python(code)
                    if os.path.exists("/tmp/plot.png"):
                        plot_bytes = open("/tmp/plot.png","rb").read()

                jawaban = tanya(client, f"Hari ini {tanggal}.\nTugas user: {prompt}\n\nKonteks:\n{hist_text}\n\nData web:\n{data_web}\n\nHasil Python:\n{hasil_py}\n\nBuat jawaban Bahasa Indonesia yang rapi dan lengkap. Gunakan tabel jika perlu. Hanya pakai data di atas, jangan mengarang.")

                laporan = f"LAPORAN OPENMANUS\nTanggal: {tanggal}\n\nTUGAS:\n{prompt}\n\nKATA KUNCI: {queries}\n\nDATA WEB:\n{data_web}\n\nHASIL PYTHON:\n{hasil_py}\n\nJAWABAN:\n{jawaban}\n"
                st.session_state.last_report = laporan
                st.session_state.last_pdf = buat_pdf_bytes(laporan)
                st.session_state.last_plot = plot_bytes
                st.session_state.messages.append({"role":"assistant","content":jawaban})
            except Exception as e:
                st.session_state.messages.append({"role":"assistant","content":f"Error: {e}"})
        st.rerun()
