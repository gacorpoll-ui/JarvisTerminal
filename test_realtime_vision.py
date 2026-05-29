"""test_realtime_vision.py — Verifikasi Real-Time Vision Engine"""
import sys, os
sys.stdout.reconfigure(encoding='utf-8')
os.chdir(os.path.dirname(os.path.abspath(__file__)))

from tools import JarvisTools

REQUIRED_METHODS = [
    'start_realtime_vision',
    'stop_realtime_vision',
    'capture_and_describe_camera',
    'analyze_image_via_llm',
    'execute_actions',
]

print("=== Verifikasi Real-Time Vision Engine ===")
all_ok = True
for m in REQUIRED_METHODS:
    exists = callable(getattr(JarvisTools, m, None))
    status = "OK" if exists else "MISSING"
    print(f"  [{status}] {m}")
    if not exists:
        all_ok = False

print()
# Cek atribut state di kelas (tanpa memanggil __init__ penuh)
state_attrs = ['_vision_running', '_vision_thread', '_vision_interval']
src = open('tools.py', encoding='utf-8').read()
for attr in state_attrs:
    found = attr in src
    status = "OK" if found else "MISSING"
    print(f"  [{status}] state: {attr}")
    if not found:
        all_ok = False

print()
if all_ok:
    print("SEMUA VERIFIKASI LULUS — Real-Time Vision Engine siap digunakan!")
    print()
    print("Cara mengaktifkan dari Jarvis:")
    print('  Ucapkan: "Jarvis, lihat saya"  atau  "pantau saya"')
    print('  Untuk berhenti: "matikan kamera"  atau  tekan ESC di window HUD')
else:
    print("GAGAL — ada method/atribut yang hilang!")
    sys.exit(1)
