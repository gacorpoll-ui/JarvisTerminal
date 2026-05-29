"""
monitor_jarvis.py - Diagnostik Sistem Jarvis v2.0
===================================================
Perubahan dari v1.x:
  - FIX: Hard-coded absolute path diganti dengan os.path.dirname(__file__)
  - NEW: Cek koneksi router API sebelum inisialisasi
  - NEW: Cek versi Python
  - NEW: Cek semua dependencies penting
  - NEW: Laporan memory saat ini (jumlah pesan)
"""

import sys
import os
import json
import time
import requests

# --- Pastikan encoding UTF-8 ---
sys.stdout.reconfigure(encoding='utf-8')

# --- Tambahkan path project secara dinamis (FIX: tidak lagi hard-coded) ---
PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, PROJECT_DIR)

print("=" * 62)
print("   JARVIS SYSTEM MONITOR v2.0 — Diagnostik Lengkap")
print("=" * 62)
print(f"   Project Dir : {PROJECT_DIR}")
print(f"   Python      : {sys.version.split()[0]}")
print("=" * 62 + "\n")


def check(label, condition, detail=""):
    status = "✅ OK     " if condition else "❌ GAGAL  "
    line = f"  [{label}] {status}"
    if detail:
        line += f"— {detail}"
    print(line)
    return condition


def separator(title=""):
    if title:
        print(f"\n  ── {title} " + "─" * (50 - len(title)))
    else:
        print("  " + "─" * 56)


# ==============================================================
# STEP 1: Cek Python Version
# ==============================================================
separator("1. PYTHON & ENVIRONMENT")
py_ok = check("Python", sys.version_info >= (3, 8),
              f"v{sys.version_info.major}.{sys.version_info.minor}")

# ==============================================================
# STEP 2: Cek Dependencies
# ==============================================================
separator("2. DEPENDENCIES")

deps = {
    "pygame"          : "pygame",
    "SpeechRecognition": "speech_recognition",
    "requests"        : "requests",
    "psutil"          : "psutil",
    "pyttsx3"         : "pyttsx3",
    "sounddevice"     : "sounddevice",
    "soundfile"       : "soundfile",
    "pyautogui"       : "pyautogui",
    "cryptography"    : "cryptography",
    "beautifulsoup4"  : "bs4",
    "pycaw"           : "pycaw",
}

for display_name, import_name in deps.items():
    try:
        __import__(import_name)
        check(display_name, True)
    except ImportError:
        check(display_name, False, "pip install " + display_name)

# Optional: piper
try:
    from piper.voice import PiperVoice
    check("piper-tts (opsional)", True)
except ImportError:
    print("  [piper-tts (opsional)] ⚠️  Tidak ada — akan pakai fallback TTS")

# ==============================================================
# STEP 3: Cek File Sistem
# ==============================================================
separator("3. FILE SISTEM")

files_to_check = {
    "config.py"           : os.path.join(PROJECT_DIR, "config.py"),
    "tools.py"            : os.path.join(PROJECT_DIR, "tools.py"),
    "jarvis.py"           : os.path.join(PROJECT_DIR, "jarvis.py"),
    "jarvis_memory.json"  : os.path.join(PROJECT_DIR, "jarvis_memory.json"),
    "jarvis_skills.json"  : os.path.join(PROJECT_DIR, "jarvis_skills.json"),
    "jarvis_vault.key"    : os.path.join(PROJECT_DIR, "jarvis_vault.key"),
}

for name, path in files_to_check.items():
    exists = os.path.exists(path)
    if exists:
        size = os.path.getsize(path)
        check(name, True, f"{size:,} bytes")
    else:
        check(name, False, "File tidak ditemukan")

# Cek model offline Piper
model_path = os.path.join(PROJECT_DIR, "voices", "alan.onnx")
if os.path.exists(model_path):
    size_mb = os.path.getsize(model_path) / (1024 * 1024)
    check("voices/alan.onnx", True, f"{size_mb:.1f} MB")
else:
    print("  [voices/alan.onnx] ⚠️  Tidak ada — TTS offline tidak tersedia")

# ==============================================================
# STEP 4: Cek Koneksi Router API
# ==============================================================
separator("4. KONEKSI ROUTER API")

try:
    from config import ROUTER_BASE_URL, ROUTER_API_KEY
    url     = f"{ROUTER_BASE_URL}/models"
    headers = {"Authorization": f"Bearer {ROUTER_API_KEY}"}
    resp    = requests.get(url, headers=headers, timeout=5)
    check("Router API", resp.status_code in [200, 404],
          f"HTTP {resp.status_code} — {ROUTER_BASE_URL}")
except requests.exceptions.ConnectionError:
    check("Router API", False, "Tidak bisa terhubung — pastikan router berjalan")
except Exception as e:
    check("Router API", False, str(e))

# ==============================================================
# STEP 5: Cek Memory File
# ==============================================================
separator("5. MEMORY PERCAKAPAN")

mem_path = os.path.join(PROJECT_DIR, "jarvis_memory.json")
if os.path.exists(mem_path):
    try:
        with open(mem_path, 'r', encoding='utf-8') as f:
            memory = json.load(f)
        system_msgs  = [m for m in memory if m['role'] == 'system']
        non_system   = [m for m in memory if m['role'] != 'system']
        check("Memory file", True, f"{len(non_system)} pesan riwayat")
        if len(non_system) > 15:
            print(f"  ⚠️  Memori cukup besar ({len(non_system)} pesan) — akan dipangkas otomatis saat Jarvis berjalan")
        # Cek konsistensi system prompt
        try:
            from config import SYSTEM_PROMPT
            if system_msgs and system_msgs[0]['content'] == SYSTEM_PROMPT:
                check("System prompt", True, "Konsisten dengan config.py")
            else:
                check("System prompt", False, "BERBEDA dengan config.py → akan di-reset saat startup")
        except Exception:
            pass
    except Exception as e:
        check("Memory file", False, f"Error baca file: {e}")
else:
    print("  [Memory file] ⚠️  Belum ada — akan dibuat saat Jarvis pertama kali jalan")

# ==============================================================
# STEP 6: Inisialisasi JarvisTools (Full Test)
# ==============================================================
separator("6. INISIALISASI JARVIS")

try:
    from tools import JarvisTools
    check("Import JarvisTools", True)
except Exception as e:
    check("Import JarvisTools", False, str(e))
    print("\n  ❌ Tidak bisa melanjutkan tanpa JarvisTools.")
    sys.exit(1)

try:
    jarvis = JarvisTools()
    check("Inisialisasi JarvisTools", True)
except Exception as e:
    check("Inisialisasi JarvisTools", False, str(e))
    sys.exit(1)

# Verifikasi method-method penting
important_methods = [
    "speak", "listen", "ask_ai", "ask_ai_stream",
    "execute_command", "get_system_status",
    "start_heartbeat", "stop_heartbeat",
    "route_command", "reset_memory", "_trim_memory",
]
separator("7. VERIFIKASI METHOD API")
for method in important_methods:
    check(f"jarvis.{method}()", hasattr(jarvis, method))

# ==============================================================
# STEP 7: Test Koneksi AI (opsional, hanya jika router online)
# ==============================================================
separator("8. TEST AI (opsional)")

try:
    print("  Mengirim pesan tes ke AI...")
    response = jarvis.ask_ai("Tes koneksi: jawab 'OK' saja.")
    if response and "maaf" not in response.lower():
        check("AI Response", True, response[:60] + ("..." if len(response) > 60 else ""))
    else:
        check("AI Response", False, response[:80])
except Exception as e:
    check("AI Response", False, str(e))

# ==============================================================
# RINGKASAN
# ==============================================================
print("\n" + "=" * 62)
print("   PEMANTAUAN SELESAI")
print("=" * 62)
print("   Jika semua ✅ OK, jalankan: python jarvis.py")
print("   atau                       : .\\run_jarvis.ps1")
print("=" * 62 + "\n")
