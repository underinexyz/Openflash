# BMC V33 - Supertonic 3 Voice Test (lightweight)
# Colab: run this file in one cell. No API key/account required.
import os, sys, subprocess, tempfile, shutil
from pathlib import Path

REPO = "https://github.com/Orlinkzz/local-voice-tts.git"
WORK = Path("/content/local-voice-tts")
OUT = Path("/content/bmc_supertonic_output")
OUT.mkdir(exist_ok=True)

def run(cmd):
    p = subprocess.run(cmd, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if p.returncode:
        raise RuntimeError(p.stdout[-5000:])
    return p.stdout

print("1/3 Memasang LocalVoiceTTS (engine Supertonic saja)...")
if not WORK.exists():
    run(["git", "clone", "--depth", "1", REPO, str(WORK)])
run([sys.executable, "-m", "pip", "install", "-q", "-e", str(WORK)])
print("2/3 Menyiapkan studio suara...")

import gradio as gr

def generate(text, gender, steps):
    text = (text or "").strip()
    if not text:
        raise gr.Error("Isi teks dulu bre.")
    if len(text) > 500:
        raise gr.Error("Maksimal 500 karakter untuk tes RAM kecil.")
    output = OUT / "hrd_supertonic.wav"
    cmd = [
        "local-voice-tts", text,
        "--lang", "id",
        "--gender", gender,
        "--steps", str(int(steps)),
        "-o", str(output)
    ]
    try:
        log = run(cmd)
    except Exception as e:
        raise gr.Error("Gagal membuat suara. Kemungkinan RAM Colab 2 GB tidak cukup atau dependensi gagal. Detail: " + str(e)[-1800:])
    if not output.exists():
        raise gr.Error("Audio tidak terbentuk. Log: " + log[-1500:])
    return str(output), "Selesai. Dengarkan hasilnya; Supertonic memakai preset perempuan/laki-laki, bukan voice cloning."

with gr.Blocks(title="BMC V33 - Supertonic Voice Test") as demo:
    gr.Markdown("# BMC — Supertonic 3 Voice Test\nTes TTS Indonesia lokal, tanpa API key dan tanpa akun. Mulai dari teks pendek untuk menghemat RAM.")
    text = gr.Textbox(label="Teks HRD", value="Halo semuanya! Selamat datang di BMC. Yuk, kita mulai acara hari ini!", lines=3, max_lines=5)
    with gr.Row():
        gender = gr.Radio(choices=[("Perempuan", "female"), ("Laki-laki", "male")], value="female", label="Preset suara")
        steps = gr.Slider(5, 12, value=8, step=1, label="Kualitas (lebih rendah lebih ringan)")
    btn = gr.Button("Buat suara", variant="primary")
    audio = gr.Audio(label="Hasil suara", type="filepath")
    status = gr.Textbox(label="Status", interactive=False)
    btn.click(generate, inputs=[text, gender, steps], outputs=[audio, status])

print("3/3 Membuka Gradio...")
demo.queue().launch(share=True, debug=False, show_error=True)
