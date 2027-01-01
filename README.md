# 🔥 DeepSeek Uncensored Chat

Chat web yang terhubung ke [Unlid API](https://unlid.ai) dengan model
`deepseek-v4.1-flash-abliterated`: DeepSeek V4.1 Flash yang refusal-nya
dihapus lewat *abliteration* (di weights-nya, bukan lewat prompt).

## Jalankan lokal

```bash
pip install -r requirements.txt
streamlit run app.py
```

Buka http://localhost:8501, lalu isi API key di bagian **🔑 API key & pengaturan**.

## Deploy ke Streamlit Community Cloud

1. Push repo ini ke GitHub. `app.py` dan `requirements.txt` harus ada di root repo.
2. Buka [share.streamlit.io](https://share.streamlit.io) → **New app** → pilih repo, branch, dan `app.py`.
3. (Opsional) Di **Advanced settings → Secrets**, isi:
   ```toml
   UNLID_API_KEY = "ul-..."
   ```
   Dengan ini, kolom API key akan terisi otomatis.

## Free tier Unlid

- 15 request/hari per API key, reset 00:00 UTC, tanpa kartu
- Context 16K, output maks 1024 token
- Top-up $5 sekali → 50 request/hari

## Catatan

- API key tidak disimpan di kode. Key hanya hidup di session browser atau Secrets.
- "Uncensored" berarti refusal berkurang. Konten ilegal tetap diblokir oleh Unlid, dan model bisa salah, jadi cek ulang info penting.
- Proyek ini tidak berafiliasi dengan DeepSeek maupun Unlid.
