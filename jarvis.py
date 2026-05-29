"""
jarvis.py - Main Loop Jarvis v2.0
===================================
Perubahan dari v1.x:
  - NEW: Banner startup dengan daftar perintah tersedia
  - NEW: Command router sebelum kirim ke AI (hemat token, lebih cepat)
  - NEW: Perintah "bersihkan memori" via suara
  - NEW: Informasi waktu di sapaan awal
  - FIX: stop_heartbeat() dipanggil dengan benar saat exit
  - FIX: Lebih banyak keyword untuk exit/shutdown
"""

import sys
sys.stdout.reconfigure(encoding='utf-8')

import datetime
import time
from config import JARVIS_VERSION
from tools import JarvisTools

BANNER = f"""
╔══════════════════════════════════════════════════════════════╗
║         J A R V I S   A I   S Y S T E M  v{JARVIS_VERSION}           ║
║             Personal AI Assistant - Terminal                 ║
╠══════════════════════════════════════════════════════════════╣
║  PERINTAH SISTEM (tanpa AI — cepat & hemat token):          ║
║   "status sistem"              → Cek CPU, RAM, Disk          ║
║   "buka [aplikasi]"            → notepad, chrome, calc       ║
║   "atur volume [0-100]"        → Atur volume suara           ║
║   "jam berapa"                 → Waktu & tanggal             ║
║   "baterai"                    → Status baterai laptop       ║
║   "screenshot"                 → Ambil tangkapan layar       ║
║   "bersihkan memori"           → Reset riwayat chat          ║
║                                                              ║
║  KAMERA & VISI ★                                            ║
║   "buka kamera"                → Snapshot + deskripsi AI     ║
║   "lihat saya" / "pantau saya" → Visi REAL-TIME (live HUD)  ║
║   "matikan kamera"             → Hentikan visi real-time     ║
║                                                              ║
║  MEMORY ENGINE v2 ★                                         ║
║   "ingat [X] adalah [Y]"       → Simpan fakta (permanen)    ║
║   "apa itu [X]"                → Recall fakta                ║
║   "lupakan [X]"                → Hapus fakta                 ║
║   "tampilkan semua ingatan"    → List semua fakta            ║
║                                                              ║
║  KELUAR: "keluar" / "exit" / "matikan sistem"               ║
╚══════════════════════════════════════════════════════════════╝
"""

def main():
    print(BANNER)

    jarvis = JarvisTools()

    # Sapaan awal dengan info waktu
    greeting = jarvis.get_time_greeting()
    now = datetime.datetime.now()
    jarvis.speak(
        f"{greeting}, Pak. Jarvis versi {JARVIS_VERSION} siap. "
        f"Sekarang pukul {now.strftime('%H:%M')}. "
        f"Ada yang bisa saya bantu?"
    )

    while True:
        try:
            command = jarvis.listen(callback_on_speech=jarvis.stop_audio)
            if not command:
                continue

            cmd_lc = command.lower().strip()

            # ─── EXIT ───────────────────────────────────────────────
            if any(w in cmd_lc for w in ['keluar', 'exit', 'matikan sistem', 'shutdown jarvis', 'tutup jarvis']):
                jarvis.stop_heartbeat()
                jarvis.stop_realtime_vision()
                jarvis.speak("Sampai jumpa kembali, Pak. Sistem Jarvis dimatikan.")
                break

            # ─── HEARTBEAT CONTROL ──────────────────────────────────
            if "mulai heartbeat" in cmd_lc:
                jarvis.start_heartbeat(interval=30)
                jarvis.speak("Heartbeat dimulai, Pak. Setiap 30 detik saya akan melapor.")
                continue

            if any(k in cmd_lc for k in ["hentikan heartbeat", "stop heartbeat", "matikan heartbeat"]):
                jarvis.stop_heartbeat()
                jarvis.speak("Heartbeat dihentikan.")
                continue

            # ─── COMMAND ROUTER (Sistem) ─────────────────────────────
            if jarvis.route_command(cmd_lc):
                continue

            # ─── DEFAULT: Kirim ke AI ────────────────────────────────
            jarvis.ask_ai_stream(command)
            time.sleep(0.1)

        except KeyboardInterrupt:
            jarvis.stop_heartbeat()
            print("\n\n[Sistem]: Dihentikan oleh pengguna (Ctrl+C).")
            sys.exit(0)
        except Exception as e:
            print(f"[Error]: {e}")
            time.sleep(1)


if __name__ == "__main__":
    main()
