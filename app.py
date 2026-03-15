import streamlit as st
import fitz
import pyttsx3
import pytesseract
from PIL import Image
import io
import os
import uuid
import time
import threading
import sounddevice as sd
import soundfile as sf

# ================= CONFIG =================
st.set_page_config(page_title="PDF Voice Reader", layout="centered")

AUDIO_DIR = "audio"
RECORD_DIR = "recordings"

os.makedirs(AUDIO_DIR, exist_ok=True)
os.makedirs(RECORD_DIR, exist_ok=True)

# 200MB upload limit
MAX_SIZE = 200 * 1024 * 1024


# ================= SESSION STATE =================
defaults = {
    "page_no": 0,
    "paused": False,
    "last_audio": None,
    "pdf_loaded": False,
}

for k, v in defaults.items():
    if k not in st.session_state:
        st.session_state[k] = v


# ================= TEXT TO SPEECH =================
def speak(text):
    def run():
        engine = pyttsx3.init()
        engine.setProperty("rate", 150)
        engine.say(text)
        engine.runAndWait()

    threading.Thread(target=run, daemon=True).start()


def save_audio(text):

    engine = pyttsx3.init()

    path = os.path.join(AUDIO_DIR, f"{uuid.uuid4()}.wav")

    engine.save_to_file(text, path)
    engine.runAndWait()

    return path


# ================= VOICE RECORD =================
def record_voice(seconds=10):

    fs = 44100
    speak("Recording started")

    audio = sd.rec(int(seconds * fs), samplerate=fs, channels=1)
    sd.wait()

    path = os.path.join(RECORD_DIR, f"note_{int(time.time())}.wav")

    sf.write(path, audio, fs)

    speak("Recording saved")

    return path


# ================= TEXT EXTRACTION =================
def extract_text(doc, page_no):

    page = doc.load_page(page_no)
    text = page.get_text()

    if text.strip():
        return text

    pix = page.get_pixmap(dpi=300)
    img = Image.open(io.BytesIO(pix.tobytes("png")))

    return pytesseract.image_to_string(img)


# ================= UI =================
st.title("📘 PDF Voice Reader")

pdf = st.file_uploader("Browse PDF", type=["pdf"])


mode = st.selectbox(
    "Reading Mode",
    ["1 Page", "5 Pages", "10 Pages", "Full PDF"]
)

# ================= FILE SIZE CHECK =================
if pdf:

    if pdf.size > MAX_SIZE:
        st.error("File size must be less than 200MB")
        st.stop()

    if not st.session_state.pdf_loaded:
        speak("PDF uploaded successfully")
        st.session_state.pdf_loaded = True
        st.session_state.page_no = 0


# ================= CONTROL BUTTONS =================
col1, col2, col3, col4, col5 = st.columns(5)

with col1:
    start_btn = st.button("▶ Start Reading")

with col2:
    pause_btn = st.button("⏸ Pause")

with col3:
    resume_btn = st.button("▶ Resume")

with col4:
    repeat_btn = st.button("🔁 Repeat")

with col5:
    record_btn = st.button("🎙 Record")


# ================= PAUSE / RESUME =================
if pause_btn:
    st.session_state.paused = True
    speak("Reading paused")

if resume_btn:
    st.session_state.paused = False
    speak("Resuming reading")


# ================= REPEAT =================
if repeat_btn and st.session_state.last_audio:
    st.audio(st.session_state.last_audio)
    speak("Repeating last section")


# ================= RECORD =================
if record_btn:
    audio = record_voice(10)
    st.audio(audio)


# ================= START READING =================
if start_btn and pdf:

    doc = fitz.open(stream=pdf.read(), filetype="pdf")

    total_pages = doc.page_count

    if mode == "Full PDF":
        pages_to_read = total_pages
    else:
        pages_to_read = int(mode.split()[0])

    start = st.session_state.page_no
    end = min(start + pages_to_read, total_pages)

    speak(f"Reading page {start + 1} to page {end}")

    text = ""

    for page in range(start, end):

        if st.session_state.paused:
            break

        text += extract_text(doc, page)

    st.session_state.page_no = end

    audio = save_audio(text)

    st.session_state.last_audio = audio

    st.audio(audio)

    st.progress(st.session_state.page_no / total_pages)

    if st.session_state.page_no >= total_pages:

        speak("End of document")

        st.success("Reading completed")