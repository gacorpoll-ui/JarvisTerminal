# config.py - Konfigurasi Terpusat Sistem Jarvis
# ================================================
# Edit file ini untuk mengubah perilaku Jarvis
# tanpa harus menyentuh kode utama.

# ==============================
# === Konfigurasi API Router ===
# ==============================
ROUTER_API_KEY  = "sk-4af290ddedbe6b4b-g1foz4-55e33f8dn"
ROUTER_BASE_URL = "http://localhost:20128/v1"
LLM_MODEL       = "combo"
ONLINE_TTS_MODEL = "edge-tts/id-ID-ArdiNeural"

# ==============================
# === Konfigurasi Suara (TTS) ===
# ==============================
OFFLINE_VOICE_MODEL = "voices/alan.onnx"
# Mode TTS: "online" → pakai router, "offline" → pakai piper, "pyttsx3" → TTS lokal
TTS_DEFAULT_MODE = "online"

# ===================================
# === Konfigurasi Speech Recognition ===
# ===================================
# Naikkan nilai ini jika Jarvis terlalu sensitif menangkap suara lingkungan/echonya sendiri.
# Nilai direkomendasikan: 800–1500. Default lama: 500 (terlalu sensitif → echo loop)
ENERGY_THRESHOLD   = 1200

# Berapa detik menunggu user mulai bicara sebelum timeout
LISTEN_TIMEOUT     = 10

# Berapa detik maksimal satu kalimat perintah
PHRASE_TIME_LIMIT  = 15

# Berapa detik jeda keheningan untuk menentukan akhir kalimat
PAUSE_THRESHOLD    = 1.5

# === KUNCI ANTI-ECHO LOOP ===
# Berapa detik Jarvis menunggu setelah selesai bicara sebelum mulai mendengarkan.
# Naikkan jika masih ada echo. Turunkan jika Jarvis terlalu lambat merespons.
POST_SPEAK_DELAY   = 1.0   # detik

# ==============================
# === Konfigurasi File ===
# ==============================
MEMORY_FILE   = "jarvis_memory.json"
SKILLS_FILE   = "jarvis_skills.json"
VAULT_KEY_FILE = "jarvis_vault.key"

# File penyimpanan fakta/pengetahuan Memory Engine v2
# Format: {"key": {"value": "...", "created": "ISO timestamp", "layer": "persistent"}}
FACTS_FILE    = "jarvis_facts.json"

# ===================================
# === Konfigurasi Memori Percakapan ===
# ===================================
# Maksimal pesan yang disimpan (di luar system prompt).
# Mencegah token overflow dan file memory membengkak.
MAX_MEMORY_MESSAGES = 20

# ==============================
# === System Prompt ===
# ==============================
SYSTEM_PROMPT = """Anda adalah Jarvis, asisten AI pribadi cerdas.
Berbicaralah dengan elegan, natural, dan singkat (maksimal 3 kalimat untuk respons biasa).
Bantu pengguna mengontrol sistem komputer dan riset.
Gunakan bahasa Indonesia yang mengalir dan sopan.
Hindari penggunaan simbol markdown seperti bintang (*), pagar (#), atau backtick (`) dalam respons suara.
Jangan mengulangi kata-kata yang baru saja Anda ucapkan."""

# ==============================
# === Keamanan PyAutoGUI ===
# ==============================
PYAUTOGUI_FAILSAFE = True   # Gerakkan mouse ke pojok layar untuk menghentikan darurat
PYAUTOGUI_PAUSE    = 0.2    # Jeda antar perintah PyAutoGUI (detik)

# ==============================
# === Informasi Versi ===
# ==============================
JARVIS_VERSION = "2.1.0"
