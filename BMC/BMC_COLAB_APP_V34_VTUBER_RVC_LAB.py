# BMC V34 - Original Indonesian VTuber Voice Lab
# Edge TTS (Indonesian source) -> NinaNinu v2 RVC voice conversion
# Colab single-file runner. Inference only; no training, no API key.
import os, sys, subprocess, shutil
from pathlib import Path

ROOT = Path("/content/bmc_v34")
MODELS = ROOT / "models"
OUT = ROOT / "output"
MODELS.mkdir(parents=True, exist_ok=True)
OUT.mkdir(parents=True, exist_ok=True)

def run(cmd, label):
    print(label)
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if p.returncode:
        raise RuntimeError(p.stdout[-5000:])
    return p.stdout

print("1/4 Install audio/TTS and RVC inference dependencies...")
run([sys.executable, "-m", "pip", "install", "-q", "edge-tts", "gradio", "soundfile", "huggingface_hub", "infer_rvc_python"], "Installing packages...")

print("2/4 Download original community RVC voice model (MIT)...")
from huggingface_hub import hf_hub_download
model_path = hf_hub_download(
    repo_id="Ninaxaep/NinaNinuv2",
    filename="ninaninuv2.pth",
    local_dir=str(MODELS)
)
index_path = hf_hub_download(
    repo_id="Ninaxaep/NinaNinuv2",
    filename="added_IVF818_Flat_nprobe_1_ninaninuv2v2.index",
    local_dir=str(MODELS)
)

print("3/4 Load RVC inference engine...")
import torch
from infer_rvc_python import BaseLoader
loader = BaseLoader(only_cpu=not torch.cuda.is_available())
loaded = loader.apply_conf(
    tag="hrd_original",
    file_model=str(model_path),
    pitch_algo="pm",
    pitch_lvl=0,
    file_index=str(index_path),
    index_influence=0.35,
    respiration_median_filtering=3,
    envelope_ratio=0.25,
    consonant_breath_protection=0.33
)
print("RVC model ready:", loaded)

import edge_tts
import gradio as gr
import asyncio

async def make_source(text, voice, rate, pitch):
    src = OUT / "hrd_source.mp3"
    communicate = edge_tts.Communicate(text, voice, rate=rate, pitch=pitch)
    await communicate.save(str(src))
    return src

def generate(text, voice, rate, pitch, convert_pitch, index_rate):
    text = (text or "").strip()
    if not text:
        raise gr.Error("Isi teks dulu bre.")
    if len(text) > 350:
        raise gr.Error("Maksimal 350 karakter per tes supaya ringan.")
    try:
        source = asyncio.run(make_source(text, voice, rate, pitch))
        result = loader(
            str(source),
            "hrd_original",
            overwrite=True,
            parallel_workers=1
        )
        if not result:
            raise RuntimeError("RVC tidak menghasilkan file audio.")
        converted = Path(result[0])
        final_path = OUT / "hrd_vtuber.wav"
        shutil.copy2(converted, final_path)
        return str(source), str(final_path), "Selesai. Bandingkan audio sumber dan hasil konversi."
    except Exception as e:
        raise gr.Error("Gagal memproses: " + str(e)[-1800:])

with gr.Blocks(title="BMC V34 - VTuber Voice Lab") as demo:
    gr.Markdown("# BMC V34 — Original VTuber Voice Lab\n**Alur:** suara Indonesia Edge TTS → konversi karakter NinaNinu v2. Model komunitas berlisensi MIT; bukan tiruan suara VTuber tertentu. Tes pendek dahulu.")
    text = gr.Textbox(label="Kalimat HRD", value="Halo semuanya! Selamat datang di BMC. Hari ini kita semangat, ya!", lines=3)
    voice = gr.Dropdown(
        choices=[
            ("Gadis — perempuan Indonesia", "id-ID-GadisNeural"),
            ("Ardi — laki-laki Indonesia", "id-ID-ArdiNeural")
        ],
        value="id-ID-GadisNeural",
        label="Suara sumber Indonesia"
    )
    with gr.Row():
        rate = gr.Dropdown(["-5%", "+0%", "+5%", "+10%"], value="+5%", label="Kecepatan")
        pitch = gr.Dropdown(["+0Hz", "+2Hz", "+4Hz", "+6Hz"], value="+2Hz", label="Pitch sumber")
    with gr.Row():
        convert_pitch = gr.Slider(-4, 8, value=2, step=1, label="Penyesuaian pitch konversi (semitone)")
        index_rate = gr.Slider(0, 0.6, value=0.35, step=0.05, label="Index influence")
    btn = gr.Button("Buat suara HRD", variant="primary")
    source_audio = gr.Audio(label="Suara sumber", type="filepath")
    converted_audio = gr.Audio(label="Suara karakter hasil konversi", type="filepath")
    status = gr.Textbox(label="Status", interactive=False)
    btn.click(generate, [text, voice, rate, pitch, convert_pitch, index_rate], [source_audio, converted_audio, status])

print("4/4 Launching Gradio...")
demo.queue().launch(share=True, show_error=True, debug=False)
