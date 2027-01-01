# BMC V35 - Pocket TTS D3-F1 Voice Lab
# Standalone voice lab; does not modify BMC V25-V34 or its database.
# Uses the documented Pocket-TTS Python API and an original female reference voice.
import os, sys, subprocess, asyncio, tempfile, traceback
from pathlib import Path

ROOT = Path("/content/bmc_v35")
OUT = ROOT / "output"
OUT.mkdir(parents=True, exist_ok=True)

def install():
    print("1/3 Installing lightweight app dependencies...", flush=True)
    subprocess.check_call([sys.executable, "-m", "pip", "install", "-q", "pocket-tts", "gradio", "huggingface_hub", "scipy"])

install()
import gradio as gr
import numpy as np
from scipy.io.wavfile import write as wav_write
from huggingface_hub import login

MODEL_ID = "acul3/pocket-tts-enid-d3-f1"
VOICE_PROMPT = "hf://kyutai/tts-voices/alba-mackenna/casual.wav"
MODEL = None
VOICE_STATE = None
LOAD_ERROR = None

def load_engine(token):
    global MODEL, VOICE_STATE, LOAD_ERROR
    if MODEL is not None and VOICE_STATE is not None:
        return "Model sudah siap."
    token = (token or "").strip()
    if token:
        login(token=token, add_to_git_credential=False)
    try:
        from pocket_tts import TTSModel
        print("2/3 Loading Pocket TTS D3-F1 (first run downloads model files)...", flush=True)
        MODEL = TTSModel.load_model(MODEL_ID)
        VOICE_STATE = MODEL.get_state_for_audio_prompt(VOICE_PROMPT)
        LOAD_ERROR = None
        return f"Model siap. Sample rate: {MODEL.sample_rate} Hz."
    except Exception as e:
        MODEL = None
        VOICE_STATE = None
        LOAD_ERROR = str(e)
        raise gr.Error("Gagal memuat model. Pastikan HF token valid dan akses model sudah disetujui. Detail: " + str(e)[-1200:])

def make_text(text, mood, intensity, pitch, rate, energy):
    tags = {
        "Ceria": "[happy]",
        "Netral": "[neutral]",
        "Sedih": "[sad]",
        "Tegas": "[angry]",
        "Bisik": "[whisper]",
    }
    return f"{tags[mood]} {intensity} {pitch} {rate} {energy} {text}".strip()

def generate(text, mood, intensity, pitch, rate, energy, token):
    global MODEL, VOICE_STATE
    text = (text or "").strip()
    if not text:
        raise gr.Error("Isi kalimat HRD dulu bre.")
    if len(text) > 450:
        raise gr.Error("Maksimal 450 karakter per tes agar runtime tetap ringan.")
    if MODEL is None or VOICE_STATE is None:
        load_engine(token)
    try:
        tagged = make_text(text, mood, intensity, pitch, rate, energy)
        audio = MODEL.generate_audio(VOICE_STATE, tagged)
        arr = audio.detach().cpu().numpy() if hasattr(audio, "detach") else np.asarray(audio)
        arr = np.asarray(arr, dtype=np.float32).reshape(-1)
        if not np.isfinite(arr).all():
            raise RuntimeError("Audio berisi nilai tidak valid.")
        peak = float(np.max(np.abs(arr))) if arr.size else 0.0
        if peak > 0:
            arr = arr / max(1.0, peak) * 0.95
        out = OUT / "hrd_pocket_tts.wav"
        wav_write(str(out), int(MODEL.sample_rate), (arr * 32767).astype(np.int16))
        return str(out), "Berhasil membuat suara HRD. Coba beberapa mood dan kontrol untuk memilih karakter yang paling cocok."
    except Exception as e:
        raise gr.Error("Gagal membuat audio: " + str(e)[-1200:])

with gr.Blocks(title="BMC V35 - Pocket TTS Voice Lab") as demo:
    gr.Markdown("""# BMC V35 — Pocket TTS Voice Lab
**TTS Bahasa Indonesia + kontrol ekspresi.** Versi uji mandiri; BMC utama dan database tidak disentuh.

Masukkan Hugging Face User Access Token di kolom rahasia. Token hanya dipakai untuk autentikasi unduhan model pada runtime ini; jangan kirim token ke chat atau commit ke GitHub.""")
    token = gr.Textbox(label="Hugging Face User Access Token (hf_...)", type="password", placeholder="Tempel token HF di sini — tidak disimpan ke file")
    text = gr.Textbox(label="Kalimat HRD", value="[happy] Halo semuanya! Selamat datang di BMC. Wah, hari ini ramai sekali! [laughs]", lines=3)
    with gr.Row():
        mood = gr.Dropdown(["Ceria", "Netral", "Sedih", "Tegas", "Bisik"], value="Ceria", label="Ekspresi")
        intensity = gr.Dropdown(["[intensity_low]", "", "[intensity_high]"], value="[intensity_low]", label="Intensitas")
    with gr.Row():
        pitch = gr.Dropdown(["[pitch0]", "[pitch1]", "[pitch2]", "[pitch3]", "[pitch4]"], value="[pitch3]", label="Pitch")
        rate = gr.Dropdown(["[rate0]", "[rate1]", "[rate2]", "[rate3]", "[rate4]", "[rate5]", "[rate6]"], value="[rate3]", label="Kecepatan")
        energy = gr.Dropdown(["[energy0]", "[energy1]", "[energy2]", "[energy3]", "[energy4]"], value="[energy2]", label="Energi")
    btn = gr.Button("Buat suara HRD", variant="primary")
    audio = gr.Audio(label="Hasil suara HRD", type="filepath")
    status = gr.Textbox(label="Status", interactive=False)
    btn.click(generate, [text, mood, intensity, pitch, rate, energy, token], [audio, status])
    gr.Markdown("Catatan: ini tahap uji suara. Belum dihubungkan ke YouTube Live Chat atau BMC utama. Jika Colab kehabisan RAM, hentikan runtime dan kirim pesan error-nya.")

print("3/3 Launching Gradio...", flush=True)
demo.queue().launch(share=True, show_error=True, debug=False, prevent_thread_lock=False)
