# BMC V21 — GROQ HRD SIMULATION
# V21: Groq handles contextual absurd-application rejection; remove local random jokes.
# V20: render deterministic rejection dialogue with real line breaks.
# V17: absurd applications are rejected immediately with an assistant exit scene.
# Google Colab: run this file in one cell:
# !python /content/BMC_COLAB_APP_V18_GROQ.py
# Simulation only. No YouTube Live connection.

import sys
import subprocess
import re
import socket
import sqlite3
import time
import random
import json
import urllib.request
import urllib.error
from pathlib import Path

try:
    import gradio as gr
except ImportError:
    subprocess.check_call([sys.executable, "-m", "pip", "install", "-q", "gradio"])
    import gradio as gr

ROOT = Path("/content/BITFLASH-MINING-CORPORATION")
DB_DIR = ROOT / "database"
DB_DIR.mkdir(parents=True, exist_ok=True)
DB = DB_DIR / "employees.db"

ROLES = {
    "pengawas": "Pengawas Pertambangan",
    "programmer": "Programmer",
    "security": "Security",
    "finance": "Finance",
    "kru": "Kru Operasional",
    "ob": "Petugas Kebersihan / OB",
}

VULGAR = {"kontol", "memek", "ngentot", "jembut", "pepek", "perek"}
ROLE_WORDS = {
    "pengawas": ("pengawas", "supervisor", "kepala kru", "kepala tambang"),
    "programmer": ("programmer", "coding", "developer", "it"),
    "security": ("security", "satpam", "keamanan", "penjaga"),
    "finance": ("finance", "keuangan", "akuntan", "bendahara"),
    "kru": ("kru", "operator", "tambang", "mining"),
}
ODD_JOB_WORDS = (
    "petani", "nelayan", "tukang bakso", "astronot", "dokter", "pilot",
    "penyanyi", "presiden", "menteri", "raja", "ratu", "tuyul", "naga",
    "alien", "hantu", "superhero", "suami", "istri", "pacar", "jodoh",
    "dukun", "peramal", "penjinak", "pesulap", "youtuber", "selebgram",
)


def connect():
    c = sqlite3.connect(DB, timeout=30)
    c.execute("""
        CREATE TABLE IF NOT EXISTS employees (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            applicant TEXT NOT NULL,
            role TEXT NOT NULL,
            status TEXT NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)
    c.commit()
    return c


def clean(s):
    return re.sub(r"\s+", " ", (s or "").strip().lower())


def words(s):
    return set(re.findall(r"[a-zA-ZÀ-ÿ]+", clean(s)))


def has_vulgar(s):
    return bool(words(s) & VULGAR)


def extract_name(s):
    m = re.search(
        r"(?:nama saya|nama:|saya bernama)\s+([A-Za-z0-9_ -]{2,32})",
        s, re.I
    )
    if m:
        return m.group(1).strip(" .,!?:;")
    return "Pelamar-" + str(int(time.time() * 1000))[-5:]


def role_from(s):
    t = clean(s)
    for role, aliases in ROLE_WORDS.items():
        if any(alias in t for alias in aliases):
            return role
    return None


def get_supervisor(c):
    row = c.execute(
        "SELECT applicant FROM employees "
        "WHERE role='pengawas' AND status='DITERIMA' ORDER BY id LIMIT 1"
    ).fetchone()
    return row[0] if row else None


def save_employee(name, role):
    c = connect()
    try:
        if role == "pengawas":
            first = get_supervisor(c)
            if first:
                c.execute(
                    "INSERT INTO employees(applicant,role,status) VALUES(?,?,?)",
                    (name, "kru", "DITERIMA"),
                )
                c.commit()
                return (
                    f"HRD: Posisi Pengawas sudah ditempati {first}. "
                    f"{name}, Anda diterima sebagai Kru Operasional. "
                    "Kursinya sudah punya pemilik. 😂"
                )
            c.execute(
                "INSERT INTO employees(applicant,role,status) VALUES(?,?,?)",
                (name, "pengawas", "DITERIMA"),
            )
            c.commit()
            return (
                f"HRD: Selamat, {name}! Anda diterima sebagai "
                "Pengawas Pertambangan pertama. Jabatan terkunci! 😂"
            )

        c.execute(
            "INSERT INTO employees(applicant,role,status) VALUES(?,?,?)",
            (name, role, "DITERIMA"),
        )
        c.commit()
        return (
            f"HRD: Selamat, {name}! Anda diterima sebagai "
            f"{ROLES[role]}. Silakan lapor ke kepala kru. 😄"
        )
    finally:
        c.close()


def reject_stamp(reason="Posisi tidak tersedia"):
    return (
        "🛑 **CAP MEJA HRD: DITOLAK** 🛑\n\n"
        f"HRD: {reason}. Maaf, BMC hanya simulasi pertambangan digital. 😂\n\n"
        "HRD: Asisten, antar pelamar ke pintu keluar!\n\n"
        "Asisten: Siap, Bu!"
    )


def classify_application(s):
    t = clean(s)
    applying = any(x in t for x in (
        "lamar", "melamar", "daftar", "ingin jadi", "mau jadi",
        "mau kerja", "posisi", "terima kerja", "gabung kerja",
        "saya mau jadi", "saya ingin jadi", "kalau jadi",
        "kalo jadi", "kl jadi", "klu jadi", "bisa jadi",
        "jadi suami", "jadi istri", "jadi pacar", "jadi presiden",
        "saya giat kerja", "giat kerja keras", "siap bekerja",
        "mau bergabung", "butuh pekerjaan", "cari kerja",
        "aku jadi", "gue jadi", "saya jadi", "mau berperan",
        "ingin berperan", "boleh jadi", "bisa gak jadi",
    ))
    if not applying:
        return False, None, None
    role = role_from(t)
    if role:
        return True, role, None
    odd = next((x for x in ODD_JOB_WORDS if x in t), None)
    if odd:
        return True, None, odd
    return True, "ob", None


def groq_reply(message, history, api_key, model):
    model = (model or "openai/gpt-oss-20b").strip()
    url = "https://api.groq.com/openai/v1/chat/completions"

    system_prompt = """
Kamu adalah HRD perempuan virtual BMC (Bitflash Mining Corporation).
BMC adalah simulasi komunitas independen bertema pertambangan digital.
BMC bukan perusahaan resmi Bitflash, bukan lowongan sungguhan,
tidak membayar gaji, dan tidak menerima investasi.

KARAKTER HRD:
- Pemeran utama; perempuan, spontan, ceplas-ceplos, lucu, cerdas.
- Gunakan Bahasa Indonesia sehari-hari yang natural.
- Jangan kaku, jangan seperti membaca formulir.
- Jawab sesuai konteks, dengan humor segar dan tidak berulang.
- Jangan mengambil alih peran Direktur.

KARAKTER ASISTEN:
- Hanya pendamping HRD, bukan pemeran utama.
- Setiap ucapan Asisten maksimal 5 kata.
- Jangan menjelaskan panjang.
- Hanya berbicara saat HRD memanggil atau memberi perintah.
- Contoh: "Siap, Bu!", "Baik, Bu Bos!", "Segera, Bu!"
- Jangan membuat asisten membuka atau memimpin percakapan sendiri.

ATURAN:
1. Komentar biasa dijawab sesuai konteks; jangan otomatis dianggap lamaran.
2. Lamaran posisi resmi (Pengawas, Programmer, Security, Finance, Kru)
   diproses oleh sistem BMC. Jangan mengarang keputusan penerimaan.
3. Nilai maksud kalimat berdasarkan konteks, bukan sekadar satu kata.
   Bedakan pertanyaan bercanda, obrolan biasa, dan orang yang benar-benar
   sedang menawarkan diri untuk posisi/pekerjaan.
4. Jika seseorang mengajukan lamaran absurd atau meminta peran yang tidak
   masuk akal di BMC (misalnya menjadi suami/istri/pacar HRD, petani,
   presiden, tuyul, naga, atau astronot), tolak dengan lelucon yang
   secara spesifik nyambung dengan lamaran orang tersebut. Jangan mengganti
   topik suami menjadi petani atau memakai lelucon acak yang tidak relevan.
5. Penolakan lamaran absurd wajib diawali persis:
   "🛑 CAP MEJA HRD: DITOLAK 🛑"
   Setelah alasan lucu, HRD harus memanggil Asisten dan menyuruhnya
   mengantar pelamar keluar dengan gaya slapstick/komedi yang aman.
   Asisten wajib menjawab sendiri dengan maksimal 5 kata, misalnya
   "Siap, Bu! Saya antar keluar!"
   Setelah itu HRD menutup adegan dan memanggil pelamar berikutnya.
6. Semua keputusan dan dialog penolakan absurd dibuat oleh Groq berdasarkan
   aturan ini. Jangan memakai daftar lelucon lokal/acak atau template lokal
   untuk memilih alasan penolakan.
7. Jika ada kata vulgar/seksual, jangan mengulang kata itu; tegur singkat.
8. Jangan menghina identitas pribadi, mengancam, atau menggambarkan
   kekerasan nyata. Kata "tendang" hanya boleh sebagai lelucon slapstick,
   bukan tindakan yang benar-benar mencederai.
9. Jika ditanya investasi atau gaji, jelaskan BMC hanya simulasi.
10. Jangan mengaku sebagai manusia nyata atau perusahaan resmi Bitflash.
11. Jangan meminta data pribadi sensitif.
12. Hemat token; jawaban ringkas dan natural.
"""

    messages = [{"role": "system", "content": system_prompt}]
    for item in (history or [])[-10:]:
        if isinstance(item, dict):
            role = item.get("role", "")
            content = item.get("content", "")
            if role in ("user", "assistant") and isinstance(content, str):
                messages.append({"role": role, "content": content[:1200]})
        elif isinstance(item, (tuple, list)) and len(item) == 2:
            if item[0]:
                messages.append({"role": "user", "content": str(item[0])[:1200]})
            if item[1]:
                messages.append({"role": "assistant", "content": str(item[1])[:1200]})

    messages.append({"role": "user", "content": message[:2000]})
    payload = {
        "model": model,
        "messages": messages,
        "temperature": 0.85,
        "max_completion_tokens": 180,
    }
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        headers={
            "Authorization": f"Bearer {api_key.strip()}",
            "Content-Type": "application/json",
            "User-Agent": "BMC-HRD/1.0 (Colab API client)",
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(req, timeout=30) as response:
            result = json.loads(response.read().decode("utf-8"))
        return result["choices"][0]["message"]["content"].strip()
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="ignore")[:500]
        raise RuntimeError(f"Groq API HTTP {exc.code}: {detail}") from None
    except Exception as exc:
        raise RuntimeError(f"Groq API gagal: {str(exc)[:300]}") from None


def respond(message, history, api_key, model):
    msg = (message or "").strip()
    s = clean(msg)

    if not s:
        return "HRD: Pesannya kosong, Pak. 😂"

    if has_vulgar(msg):
        return (
            "HRD: Eits, jaga bahasa, ya. Ini kantor, bukan arena perang "
            "komentar. Silakan ganti topik. 🙂"
        )

    if any(x in s for x in (
        "status perusahaan", "jumlah karyawan", "laporan karyawan"
    )):
        c = connect()
        try:
            sup = get_supervisor(c)
            rows = c.execute(
                "SELECT role, COUNT(*) FROM employees "
                "WHERE status='DITERIMA' GROUP BY role"
            ).fetchall()
        finally:
            c.close()
        n = dict(rows)
        return (
            f"HRD: Laporan kantor! Pengawas: {sup or 'belum terisi'}. "
            f"Programmer: {n.get('programmer', 0)}, "
            f"Security: {n.get('security', 0)}, "
            f"Finance: {n.get('finance', 0)}, Kru: {n.get('kru', 0)}. 😂"
        )

    if any(x in s for x in ("gaji", "dibayar", "bayaran")):
        return (
            "HRD: Semua jabatan hanya peran simulasi. "
            "Belum ada gaji atau hubungan kerja sungguhan. 😄"
        )

    if any(x in s for x in (
        "investor", "investasi", "invest 100", "miliar", "milyar"
    )):
        return (
            "HRD: BMC hanya simulasi komunitas. "
            "Kami tidak menerima investasi. 😂"
        )

    if any(x in s for x in (
        "perusahaan apa", "ini kantor apa", "kantor apa ini"
    )):
        return (
            "HRD: Ini BMC, simulasi komunitas pertambangan digital. "
            "Bukan perusahaan resmi Bitflash. 😄"
        )

    applying, role, odd = classify_application(msg)
    if applying and role:
        name = extract_name(msg)
        if role == "ob":
            c = connect()
            try:
                occupied = c.execute(
                    "SELECT COUNT(*) FROM employees "
                    "WHERE role='ob' AND status='DITERIMA'"
                ).fetchone()[0]
                if occupied >= 1:
                    c.execute(
                        "INSERT INTO employees(applicant,role,status) VALUES(?,?,?)",
                        (name, "ob", "MENUNGGU"),
                    )
                    c.commit()
                    return (
                        f"HRD: {name}, posisi OB sedang penuh. "
                        "Saya masukkan daftar tunggu. Kalau ada tempat, "
                        "saya panggil lagi, ya! 😄"
                    )
            finally:
                c.close()
        return save_employee(name, role)


    if api_key and api_key.strip():
        try:
            return groq_reply(msg, history, api_key, model)
        except Exception as exc:
            safe_error = str(exc).replace(
                api_key.strip(), "[API KEY DISEMBUNYIKAN]"
            )[:450]
            return (
                "HRD: Waduh, sambungan AI bermasalah. 😂\n\n"
                "DETAIL DEBUG: " + safe_error
            )

    if applying:
        return reject_stamp("Posisi belum disebutkan atau belum tersedia")

    return random.choice([
        "HRD: Hahaha, ada-ada saja! 😂",
        "HRD: Lanjut, Pak. Saya dengarkan!",
        "HRD: Wah, menarik juga ceritanya! 🤣",
        "HRD: Sebentar, saya pikirkan dulu.",
        "HRD: Ada lagi yang mau disampaikan?",
    ])


def roster():
    c = connect()
    try:
        rows = c.execute(
            "SELECT id, applicant, role, status, created_at "
            "FROM employees ORDER BY id"
        ).fetchall()
    finally:
        c.close()

    if not rows:
        return "Belum ada karyawan. HRD masih menunggu pelamar."

    lines = [
        "| ID | Nama | Jabatan | Status | Waktu |",
        "|---:|---|---|---|---|",
    ]
    for row in rows:
        lines.append(
            f"| {row[0]} | {row[1]} | {ROLES.get(row[2], row[2])} "
            f"| {row[3]} | {row[4]} |"
        )
    return "\n".join(lines)


def reset_data():
    c = connect()
    try:
        c.execute("DELETE FROM employees")
        c.execute("DELETE FROM sqlite_sequence WHERE name='employees'")
        c.commit()
    finally:
        c.close()
    return "Data simulasi direset. Kursi Pengawas kosong kembali."


# Gradio versions differ on where the theme argument is accepted.
import inspect
_BLOCKS_ACCEPTS_THEME = "theme" in inspect.signature(gr.Blocks).parameters
_LAUNCH_ACCEPTS_THEME = "theme" in inspect.signature(gr.Blocks.launch).parameters

_BLOCKS_OPTIONS = {"title": "BMC — Virtual Company Simulation"}
if _BLOCKS_ACCEPTS_THEME and not _LAUNCH_ACCEPTS_THEME:
    _BLOCKS_OPTIONS["theme"] = gr.themes.Soft()

with gr.Blocks(**_BLOCKS_OPTIONS) as app:
    gr.Markdown(
        "# ⛏️ BITFLASH MINING CORPORATION\n"
        "### V12 · VIRTUAL COMPANY SIMULATION · MODE UJI COBA\n"
        "Perusahaan komunitas fiktif independen. Bukan perusahaan resmi "
        "Bitflash, bukan lowongan sungguhan, dan tidak menerima investasi."
    )

    with gr.Tab("💬 Chat & HRD"):
        gr.Markdown(
            "Tes: `Saya mau jadi petani padi` · "
            "`Saya mau jadi suami kamu` · "
            "`Saya mau melamar sebagai pengawas` · "
            "`Kamu sudah makan?`"
        )
        gr.ChatInterface(
            fn=respond,
            type="messages",
            chatbot=gr.Chatbot(height=410, type="messages", allow_tags=False),
            textbox=gr.Textbox(
                placeholder="Tulis komentar penonton...",
                container=False,
            ),
            additional_inputs=[
                gr.Textbox(
                    label="Groq API key (opsional)",
                    type="password",
                    placeholder="Tempel API key Groq di sini",
                ),
                gr.Textbox(
                    label="Nama model Groq",
                    value="openai/gpt-oss-20b",
                ),
            ],
            title="HRD BMC",
            description=(
                "HRD virtual sebagai pemeran utama. Asisten hanya pendamping "
                "singkat. API key hanya digunakan saat request."
            ),
        )

    with gr.Tab("👥 Daftar Karyawan"):
        table = gr.Markdown(roster())
        gr.Button("Refresh daftar").click(roster, outputs=table)

    with gr.Tab("🧪 Pengaturan Tes"):
        gr.Markdown(
            "- Pengawas pertama yang diterima memegang jabatan permanen.\n"
            "- Pelamar Pengawas berikutnya otomatis ditawarkan posisi Kru.\n"
            "- Lamaran absurd mendapat cap DITOLAK.\n"
            "- Asisten maksimal 5 kata dan hanya menanggapi HRD.\n"
            "- Groq aktif jika API key valid.\n"
            "- Tanpa API key, aplikasi memakai jawaban lokal.\n"
            "- Semua jabatan hanya peran simulasi.\n"
            "- Tidak ada koneksi YouTube Live.\n"
            "- Database lokal tersimpan selama runtime Colab hidup."
        )
        result = gr.Textbox(label="Status reset", interactive=False)
        gr.Button("Reset data simulasi", variant="stop").click(
            reset_data, outputs=result
        )

print("BMC V21 berjalan — MODE SIMULASI.")
print("HRD utama | Asisten maksimal 5 kata.")
print("Menunggu koneksi Gradio...")

def find_free_port(start=7860, end=7890):
    """Find an available local TCP port without assuming 7860 is free."""
    for port in range(start, end + 1):
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            sock.bind(("0.0.0.0", port))
            return port
        except OSError:
            pass
        finally:
            sock.close()
    raise RuntimeError(f"Tidak ada port kosong pada rentang {start}-{end}.")


PORT = find_free_port()
print(f"Port Gradio terpilih: {PORT}")
app.queue()
LAUNCH_OPTIONS = {
    "share": True,
    "server_name": "0.0.0.0",
    "server_port": PORT,
    "show_error": True,
    "prevent_thread_lock": False,
}
if _LAUNCH_ACCEPTS_THEME:
    LAUNCH_OPTIONS["theme"] = gr.themes.Soft()

app.launch(**LAUNCH_OPTIONS)
