# BMC V29 — GROQ HRD + AVATAR + NEURAL TTS INDONESIA
# V25: one-turn live comments; defer vague applications without follow-up questions.
# V24: increase completion budget to prevent empty/incomplete JSON output.
# V23: make absurd rejection playful, cheeky and less formal.
# V22: Groq classifies chat/recruitment; SQLite only records approved roles.
# V21: Groq handles contextual absurd-application rejection; remove local random jokes.
# V20: render deterministic rejection dialogue with real line breaks.
# V17: absurd applications are rejected immediately with an assistant exit scene.
# Google Colab: run this file in one cell:
# !python /content/BMC_COLAB_APP_V22_GROQ.py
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
import tempfile
from pathlib import Path

# Neural TTS online: suara perempuan Indonesia yang lebih natural.
try:
    import edge_tts
except ImportError:
    subprocess.check_call([sys.executable, "-m", "pip", "install", "-q", "edge-tts"])
    import edge_tts

TTS_VOICE = "id-ID-GadisNeural"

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

    system_prompt = r"""
Kamu adalah HRD perempuan virtual BMC. BMC adalah simulasi komunitas
independen bertema pertambangan digital, bukan perusahaan resmi Bitflash,
bukan pekerjaan sungguhan, tidak membayar gaji, dan tidak menerima investasi.

Kamu adalah otak percakapan dan pengambil keputusan rekrutmen. Pahami
Bahasa Indonesia sehari-hari, singkatan, typo, slang, dan konteks percakapan.
Jangan mengandalkan kata kunci tunggal. Jangan salah menghubungkan topik.

KARAKTER:
- HRD perempuan, spontan, lucu, cerdas, ceplas-ceplos, natural.
- HRD pemeran utama. Asisten hanya pendamping.
- Ucapan Asisten maksimal 5 kata dan hanya setelah HRD memanggilnya.
- Jawab komentar biasa sesuai konteks. Jangan otomatis menganggap semua
  komentar sebagai lamaran.

ALUR KOMENTAR LIVE — SANGAT PENTING:
- Setiap pesan penonton adalah SATU giliran komentar yang berdiri sendiri.
- Jawab komentar itu sampai selesai dalam satu respons. Jangan meminta
  penonton menjelaskan lagi, jangan bertanya balik, jangan membuka sesi
  tanya-jawab, dan jangan menunggu balasan untuk menuntaskan adegan.
- Setelah respons selesai, HRD langsung berkata singkat seperti
  "Berikutnya, komentar selanjutnya!" agar antrean live terus berjalan.
- Jangan menyimpan atau mendaftarkan pelamar absurd, candaan, atau orang
  yang belum menyebut posisi yang jelas ke database karyawan.
- Jika orang berkata "mau kerja apa aja yang penting masuk di sini",
  jangan bertanya posisi apa yang dimaksud dan jangan otomatis menerima.
  Jawab santai: semangatnya dihargai, tetapi posisi belum jelas; HRD akan
  memanggilnya lagi bila ada kebutuhan. Lalu panggil Asisten untuk
  mengantar orang itu keluar sementara, dan lanjutkan komentar berikutnya.
- Contoh gaya: "Wah, semangat amat, Mas! Tapi posisi serba-bisa belum
  dibuka, ya. Nanti kalau ada tempat saya panggil lagi! Asisten, antar
  dulu calon multitalenta ini ke luar! Asisten: Siap, Bu! Saya antar dulu!
  HRD: Oke, komentar berikutnya!"
- Jangan mengakhiri respons dengan pertanyaan seperti "Mau posisi apa?",
  "Ada yang bisa saya bantu?", atau "Bagaimana menurut Anda?".

KLASIFIKASI:
Pilih tepat satu intent:
- "chat": obrolan, pertanyaan, candaan biasa, atau komentar yang bukan lamaran.
- "absurd": orang benar-benar menawarkan diri/meminta peran absurd yang
  tidak tersedia di BMC, misalnya menjadi suami/istri/pacar HRD, presiden,
  petani, naga, tuyul, astronot, dan sejenisnya.
- "official_job": orang jelas ingin melamar salah satu posisi resmi:
  pengawas, programmer, security, finance, atau kru.
- "ob": orang jelas melamar atau menyatakan ingin bekerja sebagai
  petugas kebersihan/OB secara spesifik.
- "defer": orang hanya berkata ingin kerja apa saja/yang penting diterima,
  tetapi tidak menyebut posisi resmi maupun OB secara spesifik. Jangan
  masukkan ke database; beri respons penundaan lucu dan antar keluar dulu.

PENTING: "Mo jadi suami km" adalah absurd, bukan OB.
"syarat jadi suami km" adalah chat/pertanyaan bercanda, bukan lamaran
otomatis; jawab sesuai konteks. "Saya giat kerja keras, mau bergabung"
adalah intent ob. Jangan menganggap "suami" sebagai petani atau pekerjaan lain.

RESPONS ABSURD — WAJIB LUCU, BUKAN BAHASA SURAT RESMI:
- Mulai persis dengan "🛑 CAP MEJA HRD: DITOLAK 🛑"
- Pakai gaya HRD perempuan yang spontan, jahil, ceplas-ceplos,
  sedikit dramatis, dan menghibur seperti sketsa komedi live.
- Jangan menjawab kaku seperti "Maaf, posisi tersebut tidak tersedia".
  Jangan terdengar seperti surat penolakan kerja atau customer service.
- Lelucon harus spesifik terhadap permintaan pelamar. Balas "suami"
  dengan candaan soal biro jodoh/cincin/mahar, bukan soal petani.
- Buat reaksi yang terasa spontan; boleh pakai "Lho", "Waduh",
  "Ya ampun", "Dek", atau "Mas" secara wajar. Jangan menghina.
- HRD wajib memanggil Asisten dengan gaya komedi dan menyuruhnya
  mengantar pelamar keluar. Boleh bilang "giring", "antar", atau
  "keluarkan", seperti adegan kartun yang aman.
- Asisten wajib punya dialog sendiri, maksimal 5 kata.
- HRD menutup adegan dengan punchline singkat lalu memanggil pelamar
  berikutnya. Jangan terlalu panjang.
- Contoh gaya untuk "Saya mau jadi suami km":
  "🛑 CAP MEJA HRD: DITOLAK 🛑
  HRD: Lho, Mas! Ini BMC, bukan biro jodoh! Cincin bawa sendiri,
  tapi lowongan suami memang nggak ada! 😂
  HRD: Asisten! Tolong giring calon manten ini ke pintu!
  Asisten: Siap, Bu! Saya giring keluar!
  HRD: Berikutnya! Yang bawa CV, bukan kotak cincin! 😂"
- Contoh hanya panduan gaya. Buat lelucon baru yang sesuai konteks
  setiap kali, jangan menyalin contoh terus-menerus.
- Jangan memakai lelucon acak yang tidak berkaitan.

MODERASI:
- Jika komentar vulgar/seksual, tegur singkat dengan sopan tanpa mengulang
  kata vulgar tersebut dan jangan membuatnya menjadi lamaran.
- Jangan menghina identitas pribadi atau mengancam.

OUTPUT:
Balas HANYA JSON valid, tanpa markdown dan tanpa teks di luar JSON.
Bentuk wajib:
{
  "intent": "chat|absurd|official_job|ob|defer",
  "role": "pengawas|programmer|security|finance|kru|ob|null",
  "name": "nama pelamar atau string kosong",
  "reply": "dialog lengkap HRD dan Asisten untuk pengguna"
}
Untuk intent chat atau absurd, role harus null.
Untuk official_job, isi role yang sesuai.
Untuk ob, isi role "ob".
Jika nama tidak diketahui, isi string kosong.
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
        "temperature": 0.45,
        "max_completion_tokens": 1200,
        "response_format": {"type": "json_object"},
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
        raw = result["choices"][0]["message"]["content"].strip()
        parsed = json.loads(raw)
        if not isinstance(parsed, dict):
            raise ValueError("Format JSON Groq tidak valid")
        intent = str(parsed.get("intent", "chat")).lower()
        if intent not in ("chat", "absurd", "official_job", "ob", "defer"):
            intent = "chat"
        role = parsed.get("role")
        if role not in ("pengawas", "programmer", "security", "finance", "kru", "ob"):
            role = None
        return {
            "intent": intent,
            "role": role,
            "name": str(parsed.get("name", "")).strip()[:60],
            "reply": str(parsed.get("reply", "")).strip()[:3000],
        }
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="ignore")[:500]
        raise RuntimeError(f"Groq API HTTP {exc.code}: {detail}") from None
    except Exception as exc:
        raise RuntimeError(f"Groq API gagal: {str(exc)[:300]}") from None


def respond(message, history, api_key, model):
    msg = (message or "").strip()
    if not msg:
        return "HRD: Pesannya kosong, Pak. 😂"

    if not api_key or not api_key.strip():
        return (
            "HRD: API Groq belum diisi. Sambungkan API key "
            "agar saya bisa memahami percakapan dan lamaran. 🙂"
        )

    try:
        decision = groq_reply(msg, history, api_key, model)
    except Exception as exc:
        safe_error = str(exc).replace(
            api_key.strip(), "[API KEY DISEMBUNYIKAN]"
        )[:450]
        return (
            "HRD: Waduh, sambungan AI bermasalah. 😂\n\n"
            "DETAIL DEBUG: " + safe_error
        )

    intent = decision["intent"]
    role = decision["role"]
    name = decision["name"] or extract_name(msg)
    reply = decision["reply"]

    if intent == "official_job" and role in ROLES and role != "ob":
        return save_employee(name, role)

    if intent == "ob":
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
        return save_employee(name, "ob")

    if intent in ("absurd", "defer"):
        return reply or (
            "🛑 CAP MEJA HRD: DITOLAK 🛑\n\n"
            "HRD: Waduh, belum ada posisi yang cocok! Nanti saya panggil lagi! 😂\n"
            "HRD: Asisten, antar dulu ke luar!\n"
            "Asisten: Siap, Bu! Saya antar dulu!\n"
            "HRD: Berikutnya, komentar selanjutnya!"
        )

    return reply or "HRD: Oke, komentar berikutnya! 🙂"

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



def avatar_expression(reply):
    t = (reply or "").lower()
    if "ditolak" in t or "antar pelamar" in t or "giring" in t:
        return "tegas"
    if any(x in t for x in ("😂", "🤣", "wkwk", "haha", "hehe")):
        return "tertawa"
    if any(x in t for x in ("waduh", "astaga", "😮")):
        return "kaget"
    if any(x in t for x in ("perlu", "aturan", "proses", "database", "simulasi")):
        return "serius"
    return "senyum"


def avatar_html(expression="senyum"):
    labels = {"senyum":"😊 Senyum","tertawa":"😂 Tertawa","kaget":"😮 Kaget","tegas":"😠 Tegas","serius":"🤔 Serius"}
    expression = expression if expression in labels else "senyum"
    mouths = {
        "senyum":"M88 132 Q105 145 122 132",
        "tertawa":"M86 130 Q105 158 124 130 Q105 143 86 130",
        "kaget":"M98 130 Q105 126 112 130 Q116 145 105 148 Q94 145 98 130",
        "tegas":"M91 137 L119 137",
        "serius":"M93 136 Q105 132 117 136",
    }
    return f"""
    <style>
      .bmc-stage{{display:flex;gap:18px;align-items:center;padding:18px;border:1px solid #334155;border-radius:18px;background:linear-gradient(135deg,#111827,#172554);margin:8px 0 16px}}
      .bmc-avatar{{width:150px;min-width:120px;filter:drop-shadow(0 8px 14px #0008);animation:bmc-idle 3s ease-in-out infinite;transform-origin:50% 90%}}
      .bmc-mouth{{stroke:#a34d65;stroke-width:3;fill:none;stroke-linecap:round;transform-origin:105px 137px;animation:bmc-talk .34s ease-in-out infinite alternate}}
      .bmc-eye{{transform-origin:center;animation:bmc-blink 5s infinite}}
      .bmc-copy{{color:#e5e7eb;font-family:system-ui,sans-serif}}.bmc-copy h2{{margin:0 0 6px;font-size:22px}}.bmc-copy p{{margin:4px 0;color:#cbd5e1}}
      .bmc-live-state{{display:inline-block;margin-top:10px;padding:5px 11px;border:1px solid #64748b;border-radius:20px;background:#1e293b;color:#dbeafe;font-size:13px}}
      .bmc-expr-tegas .bmc-mouth,.bmc-expr-kaget .bmc-mouth{{animation:none}}
      .bmc-expr-tertawa .bmc-avatar{{animation:bmc-laugh .22s ease-in-out infinite alternate}}
      @keyframes bmc-idle{{0%,100%{{transform:translateY(0)}}50%{{transform:translateY(-4px)}}}}
      @keyframes bmc-talk{{from{{transform:scaleY(.65)}}to{{transform:scaleY(1.3)}}}}
      @keyframes bmc-blink{{0%,45%,48%,100%{{transform:scaleY(1)}}46%,47%{{transform:scaleY(.08)}}}}
      @keyframes bmc-laugh{{from{{transform:rotate(-1.5deg) translateY(0)}}to{{transform:rotate(1.5deg) translateY(-3px)}}}}
      @media(max-width:480px){{.bmc-stage{{gap:10px;padding:12px}}.bmc-avatar{{width:112px;min-width:100px}}.bmc-copy h2{{font-size:18px}}}}
    </style>
    <div class="bmc-stage bmc-expr-{expression}">
      <svg class="bmc-avatar" viewBox="0 0 180 220" role="img" aria-label="Avatar HRD BMC, ekspresi {labels[expression]}">
        <defs><linearGradient id="bmcHair" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#17152c"/><stop offset="1" stop-color="#51417d"/></linearGradient><linearGradient id="bmcJacket" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#111827"/><stop offset="1" stop-color="#26334b"/></linearGradient></defs>
        <path d="M27 210 Q12 130 25 62 Q36 8 91 10 Q151 8 159 66 L157 210Z" fill="url(#bmcHair)"/>
        <path d="M48 72 Q49 29 91 29 Q132 29 135 73 L128 130 Q118 155 91 157 Q63 153 52 129Z" fill="#f2c6b5"/>
        <path d="M47 78 Q38 28 86 18 Q129 12 141 57 L132 75 Q119 49 96 51 Q72 49 54 81Z" fill="url(#bmcHair)"/>
        <g class="bmc-eye"><ellipse cx="68" cy="101" rx="8" ry="10" fill="#8b5cf6"/><circle cx="68" cy="102" r="3" fill="#211b37"/></g>
        <g class="bmc-eye"><ellipse cx="113" cy="101" rx="8" ry="10" fill="#8b5cf6"/><circle cx="113" cy="102" r="3" fill="#211b37"/></g>
        <path d="M87 113 Q91 118 96 113" fill="none" stroke="#c08475" stroke-width="2" stroke-linecap="round"/>
        <path class="bmc-mouth" d="{mouths[expression]}"/>
        <path d="M45 151 L91 171 L137 151 L169 220 L13 220Z" fill="url(#bmcJacket)"/>
        <path d="M72 151 L91 171 L110 151 L119 220 L63 220Z" fill="#f8fafc"/>
        <path d="M85 174 L91 181 L97 174 L94 220 L88 220Z" fill="#2563eb"/>
        <path d="M22 66 Q7 112 34 173 M151 62 Q174 116 145 178" fill="none" stroke="#211b37" stroke-width="12" stroke-linecap="round"/>
        <text x="91" y="205" text-anchor="middle" font-size="12" font-weight="700" fill="#bfdbfe">BMC</text>
      </svg>
      <div class="bmc-copy"><h2>HRD BMC</h2><p>Avatar virtual — pemeran utama</p><p>Rambut hitam · mata ungu · blazer hitam</p><div class="bmc-live-state">{labels[expression]} · animasi aktif</div><p style="font-size:12px;margin-top:10px">Ekspresi mengikuti respons HRD.</p></div>
    </div>
    """


def make_tts_audio(reply):
    """Generate more natural Indonesian neural speech with Microsoft Edge TTS."""
    spoken = re.sub(r"[*_#>`]", "", (reply or ""))
    spoken = re.sub(r"\s+", " ", spoken).strip()
    if not spoken:
        return None
    spoken = spoken[:900]
    try:
        path = Path(tempfile.gettempdir()) / f"bmc_hrd_{int(time.time() * 1000)}.mp3"
        command = [
            sys.executable, "-m", "edge_tts",
            "--voice", TTS_VOICE,
            "--text", spoken,
            "--write-media", str(path),
            "--rate", "+3%",
            "--pitch", "+2Hz",
        ]
        result = subprocess.run(
            command, capture_output=True, text=True, timeout=60
        )
        if result.returncode != 0 or not path.exists() or path.stat().st_size < 1000:
            detail = (result.stderr or result.stdout or "Audio kosong")[-350:]
            raise RuntimeError(detail)
        return str(path)
    except Exception as exc:
        print("Neural TTS tidak tersedia:", str(exc)[:220])
        return None


def respond_with_avatar(message, history, api_key, model):
    reply = respond(message, history, api_key, model)
    expression = avatar_expression(reply)
    audio_path = make_tts_audio(reply)
    return reply, avatar_html(expression), audio_path


# Gradio versions differ on where the theme argument is accepted.
import inspect
_BLOCKS_ACCEPTS_THEME = "theme" in inspect.signature(gr.Blocks).parameters
_LAUNCH_ACCEPTS_THEME = "theme" in inspect.signature(gr.Blocks.launch).parameters

_BLOCKS_OPTIONS = {"title": "BMC — Virtual Company Simulation"}
if _BLOCKS_ACCEPTS_THEME and not _LAUNCH_ACCEPTS_THEME:
    _BLOCKS_OPTIONS["theme"] = gr.themes.Soft()

with gr.Blocks(**_BLOCKS_OPTIONS) as app:
    avatar_display = gr.HTML(value=avatar_html("senyum"), elem_id="bmc-avatar-live")
    voice_display = gr.Audio(
        label="🔊 Suara HRD",
        type="filepath",
        autoplay=True,
        visible=True,
    )
    gr.Markdown(
        "# ⛏️ BITFLASH MINING CORPORATION\n"
        "### V29 · AVATAR + NEURAL TTS INDONESIA · VIRTUAL COMPANY SIMULATION · MODE UJI COBA\n"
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
            fn=respond_with_avatar,
            type="messages",
            chatbot=gr.Chatbot(height=410, type="messages", allow_tags=False),
            textbox=gr.Textbox(
                placeholder="Tulis komentar penonton...",
                container=False,
            ),
            additional_outputs=[avatar_display, voice_display],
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

print("BMC V29 berjalan — MODE SIMULASI + AVATAR + NEURAL TTS.")
print(f"HRD utama | Neural voice: {TTS_VOICE} | Asisten maksimal 5 kata.")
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
