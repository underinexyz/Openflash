# BMC V32 — FISH AUDIO VTUBER VOICE LAB
# Hosted Fish Audio API: no large local model download; works with Colab CPU/GPU.
# Requires a Fish Audio API key and a voice ID that the user owns or is licensed to use.

import os, time, tempfile, traceback
from pathlib import Path

import requests
import gradio as gr

API_URL = "https://api.fish.audio/v1/tts"
MODEL = "s3-pro-free"
OUT_DIR = Path("/content/BMC_V32_AUDIO")
OUT_DIR.mkdir(parents=True, exist_ok=True)

EXPRESSIONS = {
    "Imut VTuber": (
        "[cute youthful feminine voice, bright high pitch, light and sweet tone, "
        "playful anime VTuber delivery, natural Indonesian pronunciation]"
    ),
    "Ceria": (
        "[cheerful bubbly feminine voice, bright pitch, smiling while speaking, "
        "lively playful delivery, natural Indonesian pronunciation]"
    ),
    "Manja": (
        "[soft sweet feminine voice, gently playful and affectionate delivery, "
        "light high pitch, natural Indonesian pronunciation]"
    ),
    "Kaget": (
        "[surprised cute feminine voice, quick expressive reaction, bright high "
        "pitch, natural Indonesian pronunciation]"
    ),
    "Tegas tapi imut": (
        "[confident feminine voice, bright youthful pitch, clear firm delivery, "
        "still warm and playful, natural Indonesian pronunciation]"
    ),
    "Tertawa": (
        "[cute cheerful feminine voice, playful laugh and giggling delivery, "
        "bright high pitch, natural Indonesian pronunciation]"
    ),
}

SAMPLES = [
    "Halo semuanya! Selamat datang di kantor BMC! Hari ini kita cari kru baru, ya!",
    "Lhooo, Mas! Ini kantor BMC, bukan biro jodoh! Hahaha!",
    "Eits, jangan kabur dulu! HRD belum selesai ngomong, nih!",
]

def synthesize(api_key, voice_id, expression, text, speed):
    api_key = (api_key or "").strip()
    voice_id = (voice_id or "").strip()
    text = (text or "").strip()

    if not api_key:
        raise gr.Error("Masukkan Fish Audio API key di kolom aplikasi, jangan kirim ke chat.")
    if not voice_id:
        raise gr.Error("Masukkan Voice ID dari Fish Audio Voice Library.")
    if not text:
        raise gr.Error("Tulis dialog HRD terlebih dahulu.")
    if len(text.encode("utf-8")) > 12000:
        raise gr.Error("Teks terlalu panjang untuk tes ini. Coba di bawah 12.000 byte.")

    instruction = EXPRESSIONS.get(expression, EXPRESSIONS["Imut VTuber"])
    payload = {
        "text": instruction + " " + text,
        "reference_id": voice_id,
        "format": "mp3",
        "latency": "balanced",
        "prosody": {"speed": float(speed), "volume": 0}
    }
    headers = {
        "Authorization": "Bearer " + api_key,
        "Content-Type": "application/json",
        "model": MODEL,
    }

    try:
        response = requests.post(API_URL, headers=headers, json=payload, timeout=180)
        if response.status_code != 200:
            detail = response.text[:700]
            if response.status_code in (401, 403):
                detail = "API key tidak valid atau tidak memiliki izin TTS. Periksa Fish Audio API Keys."
            elif response.status_code == 402:
                detail = "Kuota/API credit tidak tersedia. Pastikan model s3-pro-free tersedia untuk akunmu."
            raise gr.Error(f"Fish Audio API ({response.status_code}): {detail}")

        if not response.content:
            raise gr.Error("API mengembalikan audio kosong.")
        out = OUT_DIR / f"hrd_v32_{int(time.time() * 1000)}.mp3"
        out.write_bytes(response.content)
        return str(out), f"Berhasil · model {MODEL} · ekspresi {expression} · voice ID tetap"
    except gr.Error:
        raise
    except requests.RequestException as e:
        raise gr.Error(f"Koneksi ke Fish Audio gagal: {str(e)[:300]}")
    except Exception as e:
        raise gr.Error(f"Gagal membuat suara: {str(e)[:300]}")

with gr.Blocks(title="BMC V32 — VTuber Voice Lab", theme=gr.themes.Soft()) as app:
    gr.Markdown(
        "# 🎀 BMC V32 — VTuber Voice Lab\n"
        "Tes suara HRD bergaya VTuber/anime girl. Aplikasi ini memakai Fish Audio API "
        "agar Colab tidak perlu mengunduh model AI berukuran besar. "
        "**API key hanya dimasukkan ke kolom password di halaman ini; jangan kirim ke chat.**"
    )
    with gr.Row():
        with gr.Column(scale=3):
            api_key = gr.Textbox(label="Fish Audio API key", type="password", placeholder="Tempel API key di sini")
            voice_id = gr.Textbox(label="Voice ID", placeholder="Masukkan ID suara perempuan Indonesia yang kamu pilih")
            expression = gr.Dropdown(
                choices=list(EXPRESSIONS.keys()),
                value="Imut VTuber",
                label="Gaya suara",
            )
            text = gr.Textbox(label="Dialog HRD", value=SAMPLES[0], lines=4)
            speed = gr.Slider(0.85, 1.15, value=1.0, step=0.05, label="Kecepatan bicara")
            go = gr.Button("🎧 Buat Suara VTuber", variant="primary")
        with gr.Column(scale=2):
            audio = gr.Audio(label="Hasil suara", type="filepath")
            status = gr.Textbox(label="Status", interactive=False)
    gr.Markdown("### Contoh dialog")
    with gr.Row():
        for i, sample in enumerate(SAMPLES):
            btn = gr.Button(f"Contoh {i+1}")
            btn.click(lambda value=sample: value, outputs=text)
    go.click(
        synthesize,
        inputs=[api_key, voice_id, expression, text, speed],
        outputs=[audio, status],
    )
    gr.Markdown(
        "**Penting:** ekspresi teks mengarahkan gaya bicara, tetapi karakter dasar/aksen "
        "terutama mengikuti Voice ID. Pilih suara yang memang berlisensi/diizinkan untuk "
        "digunakan. Model gratis memiliki fair-use limits; penggunaan berbayar dapat "
        "memerlukan API credit."
    )

print("BMC V32 siap. Membuka Gradio...")
app.queue()
app.launch(
    share=True,
    server_name="0.0.0.0",
    show_error=True,
    prevent_thread_lock=False,
)
