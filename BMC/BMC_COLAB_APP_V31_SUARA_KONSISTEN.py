# BMC V31 — VOXCPM2 CONSISTENT HRD VOICE
# Google Colab: GPU runtime recommended (T4 or better).
# Standalone voice laboratory; does not modify V25/V29 or the BMC database.
# VoxCPM2 supports Indonesian and voice design from natural-language descriptions.

import os, sys, subprocess, importlib.util, time, traceback
from pathlib import Path

def install_if_missing(module, package):
    if importlib.util.find_spec(module) is None:
        print(f"Installing {package} ...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", "-q", package])

install_if_missing("voxcpm", "voxcpm")
install_if_missing("soundfile", "soundfile")
install_if_missing("gradio", "gradio>=5.0")

import torch
import soundfile as sf
import gradio as gr
from voxcpm import VoxCPM

MODEL_ID = "openbmb/VoxCPM2"
OUT_DIR = Path("/content/BMC_V30_AUDIO")
OUT_DIR.mkdir(parents=True, exist_ok=True)

# Identitas suara dibuat sama persis pada semua mode.
# Yang berubah hanya cara membawakan dialog, bukan aksen atau karakter pembicara.
VOICE_IDENTITY = (
    "One consistent adult female speaker, the same woman in every generation. "
    "Native Indonesian speaker from Indonesia, speaking only Bahasa Indonesia "
    "with a clear everyday Indonesian accent (Bahasa Indonesia baku-santai). "
    "Warm, youthful, cute but mature feminine voice, soft-bright mid-high pitch, "
    "natural Indonesian vowels and consonants. No English accent, no Malaysian "
    "or Malay accent, no foreign accent, no code-switching. Keep this exact "
    "speaker identity, vocal age, pitch range, and accent unchanged."
)

VOICE_STYLES = {
    "HRD Natural — ngobrol santai": (
        VOICE_IDENTITY + " "
        "Delivery: relaxed friendly conversation, natural rhythm, gentle smile, "
        "subtle intonation, clear words, not theatrical."
    ),
    "HRD Ceria — bercanda": (
        VOICE_IDENTITY + " "
        "Delivery: cheerful and playful, smiling while speaking, lively but "
        "controlled Indonesian intonation. Do not change the speaker identity."
    ),
    "HRD Tegas — mengatur kantor": (
        VOICE_IDENTITY + " "
        "Delivery: composed and firm, confident emphasis, measured pace, still "
        "warm and conversational. Do not lower or alter the speaker identity."
    ),
    "HRD Kaget — reaksi spontan": (
        VOICE_IDENTITY + " "
        "Delivery: briefly surprised and amused, a natural rising intonation, "
        "spontaneous but believable. Do not change the speaker identity."
    ),
}

SAMPLE_LINES = [
    "Lho, Mas! Ini kantor BMC, bukan biro jodoh! Cincin dibawa sendiri, lowongan suami belum tersedia! Hahaha!",
    "Wah, selamat datang di BMC! Silakan duduk dulu. Kita lihat, posisi apa yang paling cocok buat kamu.",
    "Sebentar, sebentar. Yang itu jangan disentuh dulu, ya. Nanti satu kantor ikut panik!",
]

print("=" * 58)
print("BMC V31 — SUARA HRD KONSISTEN")
print("Model:", MODEL_ID)
print("Python:", sys.version.split()[0])
print("PyTorch:", torch.__version__)
print("CUDA tersedia:", torch.cuda.is_available())
if torch.cuda.is_available():
    print("GPU:", torch.cuda.get_device_name(0))
else:
    print("PERINGATAN: GPU tidak aktif. Model 2B akan sangat lambat di CPU.")
print("=" * 58)
print("Memuat model VoxCPM2. Unduhan pertama cukup besar; tunggu sampai selesai...")

try:
    model = VoxCPM.from_pretrained(MODEL_ID, load_denoiser=False)
    print("MODEL SIAP. Silakan uji suara HRD di halaman Gradio.")
except Exception as e:
    print("\nGAGAL MEMUAT MODEL:")
    traceback.print_exc()
    raise RuntimeError(
        "VoxCPM2 gagal dimuat. Pastikan Colab memakai GPU, runtime Python didukung, "
        "dan koneksi internet aktif. Lihat error di atas."
    ) from e

def generate_voice(text, style, custom_direction, steps):
    text = (text or "").strip()
    if not text:
        raise gr.Error("Tulis kalimat yang ingin diucapkan HRD.")
    if len(text) > 700:
        raise gr.Error("Untuk tes awal, batasi teks maksimal 700 karakter.")
    description = VOICE_STYLES.get(style, VOICE_STYLES["HRD Natural — ngobrol santai"])
    if (custom_direction or "").strip():
        description += " Delivery note only: " + custom_direction.strip()[:180] + ". Keep the exact same Indonesian female speaker, voice identity and Indonesian accent; do not imitate another accent or change the speaker."
    prompt = f"({description}) {text}"
    try:
        started = time.time()
        wav = model.generate(
            text=prompt,
            cfg_value=2.0,
            inference_timesteps=int(steps),
        )
        filename = OUT_DIR / f"hrd_{int(time.time() * 1000)}.wav"
        sf.write(str(filename), wav, model.tts_model.sample_rate)
        elapsed = time.time() - started
        status = (
            f"Berhasil dibuat · {elapsed:.1f} detik · "
            f"{model.tts_model.sample_rate} Hz"
        )
        return str(filename), status
    except Exception as e:
        raise gr.Error(f"Generate audio gagal: {str(e)[:500]}")

with gr.Blocks(title="BMC V31 — Suara HRD Konsisten", theme=gr.themes.Soft()) as app:
    gr.Markdown(
        "# 🎙️ BMC V31 — Suara HRD Konsisten\n"
        "Uji suara HRD dengan identitas dan aksen Indonesia yang dikunci. Pilih ekspresi, masukkan dialog, "
        "lalu tekan **Buat Suara**. Ini laboratorium suara terpisah; V29 tetap aman."
    )
    with gr.Row():
        with gr.Column(scale=3):
            style = gr.Dropdown(
                choices=list(VOICE_STYLES.keys()),
                value="HRD Natural — ngobrol santai",
                label="Karakter suara HRD",
            )
            text = gr.Textbox(
                label="Dialog HRD",
                value=SAMPLE_LINES[0],
                lines=4,
                placeholder="Tulis dialog Bahasa Indonesia...",
            )
            custom = gr.Textbox(
                label="Arahan cara bicara saja (opsional)",
                placeholder="Contoh: sedikit lebih cepat, jeda sebentar sebelum tertawa...",
            )
            steps = gr.Slider(8, 20, value=10, step=2, label="Kualitas / langkah inferensi")
            generate = gr.Button("🎧 Buat Suara HRD", variant="primary")
        with gr.Column(scale=2):
            audio = gr.Audio(label="Hasil suara HRD", type="filepath")
            status = gr.Textbox(label="Status", interactive=False)
    gr.Markdown("### Contoh dialog cepat")
    with gr.Row():
        for i, line in enumerate(SAMPLE_LINES):
            btn = gr.Button(f"Contoh {i+1}")
            btn.click(lambda value=line: value, outputs=text)
    generate.click(
        generate_voice,
        inputs=[text, style, custom, steps],
        outputs=[audio, status],
    )
    gr.Markdown(
        "**Catatan:** kualitas dan kecepatan tergantung GPU. Model pertama kali "
        "diunduh ke cache Colab. Hasil suara AI harus tetap dikenali sebagai suara virtual."
    )

print("Gradio siap. Membuka halaman uji suara...")
app.queue()
app.launch(
    share=True,
    server_name="0.0.0.0",
    show_error=True,
    prevent_thread_lock=False,
)
