# BMC V34.1 - Original Indonesian VTuber Voice Lab
# Edge TTS Indonesian -> RVC voice conversion (NinaNinu v2)
# Model filenames are discovered from the Hugging Face repo to avoid stale README paths.
import os, sys, subprocess, shutil, asyncio
from pathlib import Path

ROOT = Path("/content/bmc_v34")
MODELS = ROOT / "models"
OUT = ROOT / "output"
MODELS.mkdir(parents=True, exist_ok=True)
OUT.mkdir(parents=True, exist_ok=True)

def run(cmd, label):
    print(label, flush=True)
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if p.returncode:
        raise RuntimeError(p.stdout[-5000:])
    return p.stdout

print("1/4 Install dependencies...", flush=True)
run([sys.executable, "-m", "pip", "install", "-q", "edge-tts", "gradio", "soundfile", "huggingface_hub", "infer_rvc_python"], "Installing...")

print("2/4 Find the real model filenames in Hugging Face...", flush=True)
from huggingface_hub import HfApi, hf_hub_download
REPO = "Ninaxaep/NinaNinuv2"
api = HfApi()
files = api.list_repo_files(repo_id=REPO, repo_type="model")
pth_files = [f for f in files if f.lower().endswith(".pth")]
index_files = [f for f in files if f.lower().endswith(".index")]
if not pth_files:
    raise RuntimeError("Repo NinaNinuv2 tidak menyediakan file .pth. File yang ditemukan: " + repr(files))
# Prefer the model weight under weights/ if several files exist.
model_file = next((f for f in pth_files if "/weights/" in "/" + f), pth_files[0])
index_file = next((f for f in index_files if "ninaninu" in f.lower()), index_files[0] if index_files else None)
print("Model:", model_file, flush=True)
print("Index:", index_file or "none (optional)", flush=True)
model_path = hf_hub_download(repo_id=REPO, filename=model_file, local_dir=str(MODELS))
index_path = hf_hub_download(repo_id=REPO, filename=index_file, local_dir=str(MODELS)) if index_file else ""

print("3/4 Load RVC inference engine...", flush=True)
import torch
from infer_rvc_python import BaseLoader
loader = BaseLoader(only_cpu=not torch.cuda.is_available())
print("RVC engine ready. GPU:", torch.cuda.is_available(), flush=True)

import edge_tts
import gradio as gr

async def make_source(text, voice, rate, pitch):
    src = OUT / "hrd_source.mp3"
    await edge_tts.Communicate(text, voice, rate=rate, pitch=pitch).save(str(src))
    return src

def generate(text, voice, rate, pitch, convert_pitch, index_rate):
    text = (text or "").strip()
    if not text:
        raise gr.Error("Isi teks dulu bre.")
    if len(text) > 300:
        raise gr.Error("Maksimal 300 karakter per tes supaya ringan.")
    try:
        source = asyncio.run(make_source(text, voice, rate, pitch))
        # Configure the requested pitch/index settings before conversion.
        loader.apply_conf(
            tag="hrd_original",
            file_model=str(model_path),
            pitch_algo="pm",
            pitch_lvl=int(convert_pitch),
            file_index=str(index_path) if index_path else "",
            index_influence=float(index_rate),
            respiration_median_filtering=3,
            envelope_ratio=0.25,
            consonant_breath_protection=0.33
        )
        result = loader(str(source), "hrd_original", overwrite=True, parallel_workers=1)
        if not result:
            raise RuntimeError("RVC tidak menghasilkan file audio.")
        converted = Path(result[0])
        if not converted.exists():
            raise RuntimeError("File hasil konversi tidak ditemukan: " + str(converted))
        final_path = OUT / "hrd_vtuber.wav"
        shutil.copy2(converted, final_path)
        return str(source), str(final_path), "Berhasil. Bandingkan suara sumber dan suara karakter."
    except Exception as e:
        raise gr.Error("Gagal memproses: " + str(e)[-1600:])

with gr.Blocks(title="BMC V34.1 - VTuber Voice Lab") as demo:
    gr.Markdown("# BMC V34.1 — Original VTuber Voice Lab\n**Edge TTS Indonesia → NinaNinu v2 RVC.** Nama file model dicari otomatis dari repo Hugging Face, tidak lagi mengandalkan nama file README yang sudah tidak sesuai. Model NinaNinu v2 berlisensi MIT; dokumentasinya mencatat bunyi huruf S kadang agak robotik.")
    text = gr.Textbox(label="Kalimat HRD", value="Halo semuanya! Selamat datang di BMC. Hari ini kita semangat, ya!", lines=3)
    voice = gr.Dropdown(
        choices=[("Gadis — perempuan Indonesia", "id-ID-GadisNeural"), ("Ardi — laki-laki Indonesia", "id-ID-ArdiNeural")],
        value="id-ID-GadisNeural", label="Suara sumber Indonesia"
    )
    with gr.Row():
        rate = gr.Dropdown(["-5%", "+0%", "+5%", "+10%"], value="+5%", label="Kecepatan sumber")
        pitch = gr.Dropdown(["+0Hz", "+2Hz", "+4Hz", "+6Hz"], value="+2Hz", label="Pitch sumber")
    with gr.Row():
        convert_pitch = gr.Slider(-4, 8, value=2, step=1, label="Pitch konversi (semitone)")
        index_rate = gr.Slider(0, 0.6, value=0.35, step=0.05, label="Index influence")
    btn = gr.Button("Buat suara HRD", variant="primary")
    source_audio = gr.Audio(label="Suara sumber", type="filepath")
    converted_audio = gr.Audio(label="Suara karakter hasil konversi", type="filepath")
    status = gr.Textbox(label="Status", interactive=False)
    btn.click(generate, [text, voice, rate, pitch, convert_pitch, index_rate], [source_audio, converted_audio, status])

print("4/4 Launch Gradio...", flush=True)
demo.queue().launch(share=True, show_error=True, debug=False)
