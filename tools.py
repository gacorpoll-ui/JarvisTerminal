"""
tools.py - Core Engine Jarvis v2.1
===================================
Perubahan dari v2.0:
  - NEW: Memory Engine v2 — sistem memori berlapis (session + persistent)
         Setara browser sessionStorage + localStorage untuk Python terminal
  - NEW: remember(), recall(), forget(), list_memories()
  - NEW: Voice commands: 'ingat X adalah Y', 'apa itu X', 'lupakan X', dll
  - NEW: jarvis_facts.json untuk penyimpanan fakta persisten

Perubahan dari v1.x:
  - FIX: Anti-echo loop (POST_SPEAK_DELAY setelah Jarvis bicara)
  - FIX: stop_heartbeat() ditambahkan (dulu hilang → crash)
  - FIX: ask_ai() non-streaming ditambahkan
  - FIX: execute_command() ditambahkan
  - FIX: Memory trimming (MAX_MEMORY_MESSAGES) untuk cegah token overflow
  - FIX: System prompt consistency check saat load memory
  - FIX: Silent failure diganti dengan [WARN] logging
  - FIX: Hard-coded path diganti dengan os.path
  - NEW: Command router (perintah sistem tanpa AI)
  - NEW: pyttsx3 sebagai fallback TTS layer ke-3
  - NEW: set_volume(), take_screenshot(), reset_memory()
"""

import pyttsx3
import psutil
import requests
import subprocess
import os
import re
import datetime
import tempfile
import io
import pygame
import speech_recognition as sr
import json
import threading
import time
import pyautogui
import sounddevice as sd
import soundfile as sf
from cryptography.fernet import Fernet

from config import (
    ROUTER_API_KEY, ROUTER_BASE_URL, LLM_MODEL, ONLINE_TTS_MODEL,
    OFFLINE_VOICE_MODEL, TTS_DEFAULT_MODE,
    ENERGY_THRESHOLD, LISTEN_TIMEOUT, PHRASE_TIME_LIMIT,
    PAUSE_THRESHOLD, POST_SPEAK_DELAY,
    MEMORY_FILE, SKILLS_FILE, VAULT_KEY_FILE, FACTS_FILE,
    MAX_MEMORY_MESSAGES, SYSTEM_PROMPT,
    PYAUTOGUI_FAILSAFE, PYAUTOGUI_PAUSE
)

# === Keamanan PyAutoGUI ===
pyautogui.FAILSAFE = PYAUTOGUI_FAILSAFE
pyautogui.PAUSE    = PYAUTOGUI_PAUSE


class JarvisTools:
    def __init__(self):
        # --- Audio & Status ---
        pygame.mixer.init()
        self.is_speaking   = False
        self._speak_end_time = 0.0   # Waktu terakhir Jarvis selesai bicara
        self.speak_lock    = threading.Lock()

        # --- Speech Recognition ---
        self.recognizer = sr.Recognizer()
        self.recognizer.pause_threshold  = PAUSE_THRESHOLD
        self.recognizer.energy_threshold = ENERGY_THRESHOLD

        # --- AI State ---
        self.ask_ai_stream_active = False
        self._heartbeat_running   = False

        # --- Memory ---
        self.memory_file = MEMORY_FILE
        self.load_memory()

        # --- TTS: Layer 3 - pyttsx3 fallback ---
        self._pyttsx3_engine = None
        try:
            self._pyttsx3_engine = pyttsx3.init()
            self._pyttsx3_engine.setProperty('rate', 145)
            print("[Sistem]: pyttsx3 fallback TTS dimuat.")
        except Exception as e:
            print(f"[WARN] pyttsx3 tidak tersedia: {e}")

        # --- TTS: Layer 2 - Piper offline voice ---
        self.piper_voice = None
        try:
            from piper.voice import PiperVoice
            base_dir   = os.path.dirname(os.path.abspath(__file__))
            model_path = os.path.join(base_dir, OFFLINE_VOICE_MODEL)
            if os.path.exists(model_path):
                self.piper_voice = PiperVoice.load(model_path)
                print("[Sistem]: Offline Alan Voice (Piper) dimuat.")
            else:
                print(f"[WARN] Model Piper tidak ditemukan: {model_path}")
        except Exception as e:
            print(f"[WARN] Piper tidak tersedia: {e}")

        # --- Skills & Security ---
        self.skills_file = SKILLS_FILE
        self.load_skills()
        self.key_file = VAULT_KEY_FILE
        self.init_security()

        # --- Memory Engine v2 ---
        self._init_memory_engine()

        # --- Real-Time Vision ---
        self._vision_running  = False
        self._vision_thread   = None
        self._vision_interval = 8   # Detik antar analisis AI (agar tidak spam API)

    # =========================================================
    # ===               AUDIO MANAGEMENT                    ===
    # =========================================================

    def stop_audio(self):
        """Menghentikan semua audio yang sedang diputar (non-blocking)."""
        if pygame.mixer.music.get_busy():
            pygame.mixer.music.stop()
            pygame.mixer.music.unload()
        try:
            sd.stop()
        except Exception:
            pass
        self.is_speaking = False

    def speak(self, text, mode=None):
        """
        Text-to-Speech dengan 3 layer fallback:
          1. Online TTS (router)
          2. Offline Piper TTS (alan.onnx)
          3. pyttsx3 lokal

        FIX: Mencatat _speak_end_time untuk mencegah echo loop di listen().
        """
        if not text or not text.strip():
            return

        if mode is None:
            mode = TTS_DEFAULT_MODE

        with self.speak_lock:
            print(f"\n[Jarvis]: {text}")
            self.is_speaking = True
            success = False

            # --- Layer 1: Online TTS ---
            if mode == "online":
                url     = f"{ROUTER_BASE_URL}/audio/speech"
                headers = {"Authorization": f"Bearer {ROUTER_API_KEY}"}
                payload = {"model": ONLINE_TTS_MODEL, "input": text}
                try:
                    res = requests.post(url, headers=headers, json=payload, timeout=15)
                    if res.status_code == 200:
                        audio_data = io.BytesIO(res.content)
                        pygame.mixer.music.load(audio_data)
                        pygame.mixer.music.play()
                        while pygame.mixer.music.get_busy():
                            time.sleep(0.05)
                        success = True
                    else:
                        print(f"[WARN] Online TTS gagal, HTTP {res.status_code}")
                except Exception as e:
                    print(f"[WARN] Online TTS error: {e}")

            # --- Layer 2: Piper Offline ---
            if not success and self.piper_voice:
                try:
                    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as wav_file:
                        temp_wav = wav_file.name
                    with open(temp_wav, "wb") as f:
                        self.piper_voice.synthesize(text, f)
                    audio_data, fs = sf.read(temp_wav)
                    sd.play(audio_data, fs)
                    sd.wait()
                    try:
                        os.remove(temp_wav)
                    except Exception:
                        pass
                    success = True
                except Exception as e:
                    print(f"[WARN] Piper TTS error: {e}")

            # --- Layer 3: pyttsx3 fallback ---
            if not success and self._pyttsx3_engine:
                try:
                    self._pyttsx3_engine.say(text)
                    self._pyttsx3_engine.runAndWait()
                    success = True
                except Exception as e:
                    print(f"[WARN] pyttsx3 error: {e}")

            if not success:
                print("[WARN] Semua TTS gagal - respons hanya ditampilkan sebagai teks.")

            self.is_speaking    = False
            self._speak_end_time = time.time()  # ← Kunci anti-echo loop

    # =========================================================
    # ===            SPEECH RECOGNITION                     ===
    # =========================================================

    def listen(self, callback_on_speech=None):
        """
        Mendengarkan perintah suara.

        FIX ECHO LOOP: Menunggu POST_SPEAK_DELAY detik setelah Jarvis
        selesai bicara sebelum mikrofon aktif. Ini mencegah mikrofon
        menangkap suara Jarvis sendiri sebagai perintah baru.
        """
        # --- Anti-Echo: Tunggu jeda pasca-bicara ---
        elapsed = time.time() - self._speak_end_time
        if elapsed < POST_SPEAK_DELAY:
            time.sleep(POST_SPEAK_DELAY - elapsed)

        with sr.Microphone() as source:
            print("\r[Jarvis]: (Mendengarkan...)", end="", flush=True)
            if not self.is_speaking:
                try:
                    self.recognizer.adjust_for_ambient_noise(source, duration=0.3)
                except Exception as e:
                    print(f"[WARN] Adjust ambient noise gagal: {e}")

            try:
                audio = self.recognizer.listen(
                    source,
                    timeout=LISTEN_TIMEOUT,
                    phrase_time_limit=PHRASE_TIME_LIMIT
                )

                if callback_on_speech and not self.is_speaking:
                    callback_on_speech()

                command = self.recognizer.recognize_google(audio, language='id-ID')
                print(f"\r[Anda]: {command}              ")
                return command.lower()

            except sr.WaitTimeoutError:
                # Timeout normal - tidak perlu log
                return ""
            except sr.UnknownValueError:
                # Tidak ada suara yang dikenali
                return ""
            except Exception as e:
                print(f"[WARN] Listen error: {e}")
                return ""

    # =========================================================
    # ===              AI COMMUNICATION                     ===
    # =========================================================

    def ask_ai(self, user_text):
        """
        Non-streaming AI response.
        FIX: Method ini sebelumnya tidak ada → test_full.py crash.
        """
        url      = f"{ROUTER_BASE_URL}/chat/completions"
        messages = self.chat_history + [{"role": "user", "content": user_text}]
        payload  = {"model": LLM_MODEL, "messages": messages, "stream": False}
        headers  = {"Authorization": f"Bearer {ROUTER_API_KEY}"}
        try:
            response = requests.post(url, headers=headers, json=payload, timeout=30)
            response.raise_for_status()
            data = response.json()
            return data['choices'][0]['message']['content']
        except Exception as e:
            print(f"[AI Error]: {e}")
            return "Maaf, koneksi ke otak saya terganggu."

    def ask_ai_stream(self, user_text):
        """
        Streaming AI response - buffer semua token dulu, baru bicara sekaligus.
        FIX: Error handling lebih baik + rollback chat history jika gagal.
        """
        url     = f"{ROUTER_BASE_URL}/chat/completions"
        headers = {"Authorization": f"Bearer {ROUTER_API_KEY}"}
        self.chat_history.append({"role": "user", "content": user_text})

        # Suntikkan fakta Memory Engine ke konteks agar AI tahu apa yang diingat
        messages = list(self.chat_history)
        facts_ctx = self.inject_facts_to_context()
        if facts_ctx:
            # Sisipkan sebagai pesan system tambahan sebelum pesan user terakhir
            messages.insert(-1, {"role": "system", "content": facts_ctx})

        payload = {
            "model": LLM_MODEL,
            "messages": messages,
            "stream": True
        }

        full_response = ""
        self.ask_ai_stream_active = True

        try:
            print("[Jarvis sedang berpikir...]")
            response = requests.post(
                url, headers=headers, json=payload, stream=True, timeout=30
            )
            response.raise_for_status()

            for line in response.iter_lines():
                if line:
                    line_text = line.decode('utf-8').replace('data: ', '')
                    if line_text == "[DONE]":
                        break
                    try:
                        data    = json.loads(line_text)
                        content = data['choices'][0]['delta'].get('content', '')
                        full_response += content
                    except Exception:
                        continue

            if full_response.strip():
                # Bersihkan markdown dan tag aksi untuk TTS
                clean = full_response.strip()
                clean = re.sub(r'<action\s+[^>]+/>', '', clean) # Hapus tag action
                clean = re.sub(r'\*+', '', clean)   # hapus *bold* **bold**
                clean = re.sub(r'#+\s?', '', clean) # hapus ### heading
                clean = re.sub(r'`+', '', clean)    # hapus `code`
                clean = re.sub(r'_+', '', clean)    # hapus _italic_
                self.speak(clean, TTS_DEFAULT_MODE)

            # Eksekusi aksi yang diperintahkan AI
            self.execute_actions(full_response)

            self.chat_history.append({"role": "assistant", "content": full_response})
            self._trim_memory()
            self.save_memory()
            return full_response

        except Exception as e:
            print(f"[AI Error]: {e}")
            # Rollback: hapus user message yang gagal
            if self.chat_history and self.chat_history[-1]['role'] == 'user':
                self.chat_history.pop()
            return "Maaf, koneksi ke otak saya terganggu."
        finally:
            self.ask_ai_stream_active = False

    # =========================================================
    # ===             COMMAND ROUTER                        ===
    # =========================================================

    def route_command(self, command):
        """
        Mengarahkan perintah ke handler sistem sebelum dikirim ke AI.
        Return True jika ditangani, False jika harus diteruskan ke AI.

        NEW: Menghemat token API dan lebih cepat untuk perintah sistem.
        """
        cmd = command.lower().strip()

        # --- Status Sistem ---
        if any(k in cmd for k in ["status sistem", "cek sistem", "status cpu", "cpu berapa", "cek memori"]):
            self.get_system_status()
            return True

        # --- Kamera: Sekali tangkap ---
        if any(k in cmd for k in ["buka kamera", "aktifkan kamera", "deskripsikan kamera", "lihat apa", "deskripsikan apa yang dilihat"]):
            self.capture_and_describe_camera()
            return True

        # --- Kamera: Mode Real-Time (terus-menerus melihat) ---
        if any(k in cmd for k in ["lihat saya", "pantau saya", "awasi saya", "mode kamera", "realtime kamera",
                                   "kamera real time", "aktifkan visi", "mulai melihat", "jarvis lihat saya"]):
            if not self._vision_running:
                self.speak("Baik Pak, saya akan mengawasi secara langsung melalui kamera. Ucapkan tutup kamera untuk menghentikannya.")
                self.start_realtime_vision()
            else:
                self.speak("Mode visi real-time sudah aktif, Pak.")
            return True

        # --- Hentikan Kamera Real-Time ---
        if any(k in cmd for k in ["matikan kamera", "tutup kamera", "hentikan visi", "stop kamera",
                                   "nonaktifkan kamera", "tutup visi", "stop visi"]):
            if self._vision_running:
                self.stop_realtime_vision()
                self.speak("Mode visi real-time dimatikan, Pak.")
            else:
                self.speak("Kamera real-time tidak sedang aktif, Pak.")
            return True

        # --- Buka Aplikasi ---
        app_map = {
            "notepad": "notepad",
            "kalkulator": "calc",
            "chrome": "chrome",
            "browser": "chrome",
            "explorer": "explorer",
            "file manager": "explorer",
            "cmd": "cmd",
            "terminal": "cmd",
            "task manager": "taskmgr",
            "paint": "mspaint",
            "word": "winword",
            "excel": "excel",
            "vs code": "code",
            "vscode": "code",
            "spotify": "spotify",
            "discord": "discord",
        }
        if cmd.startswith("buka "):
            app_keyword = cmd.replace("buka ", "").strip()
            for key, app in app_map.items():
                if key in app_keyword:
                    if self.open_application(app):
                        self.speak(f"Membuka {key} sekarang, Pak.")
                    else:
                        self.speak(f"Maaf, gagal membuka {key}.")
                    return True

        # --- Atur Volume ---
        if any(k in cmd for k in ["volume", "atur suara", "keraskan", "kecilkan"]):
            numbers = re.findall(r'\d+', cmd)
            if numbers:
                level = int(numbers[0])
                self.set_volume(level)
                self.speak(f"Volume telah diatur ke {level} persen, Pak.")
                return True
            elif "keraskan" in cmd:
                self.speak("Berapa persen volume yang diinginkan, Pak?")
                return True

        # --- Waktu & Tanggal ---
        if any(k in cmd for k in ["jam berapa", "waktu sekarang", "pukul berapa", "tanggal berapa", "hari apa"]):
            now = datetime.datetime.now()
            day_id = ["Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu"]
            month_id = ["", "Januari", "Februari", "Maret", "April", "Mei", "Juni",
                        "Juli", "Agustus", "September", "Oktober", "November", "Desember"]
            self.speak(
                f"Sekarang hari {day_id[now.weekday()]}, "
                f"tanggal {now.day} {month_id[now.month]} {now.year}, "
                f"pukul {now.strftime('%H:%M')}."
            )
            return True

        # --- Reset Memori ---
        if any(k in cmd for k in ["bersihkan memori", "reset memori", "hapus memori", "mulai ulang percakapan"]):
            self.reset_memory()
            self.speak("Memori percakapan telah dibersihkan, Pak. Kita mulai dari awal.")
            return True

        # --- Screenshot ---
        if any(k in cmd for k in ["screenshot", "tangkap layar", "ambil screenshot"]):
            self.take_screenshot()
            return True

        # --- Informasi Baterai ---
        if any(k in cmd for k in ["baterai", "daya laptop", "charge"]):
            try:
                battery = psutil.sensors_battery()
                if battery:
                    status = "sedang mengisi daya" if battery.power_plugged else "tidak dicolok"
                    self.speak(f"Baterai saat ini {battery.percent:.0f} persen, {status}.")
                else:
                    self.speak("Tidak bisa membaca informasi baterai, Pak.")
            except Exception:
                self.speak("Informasi baterai tidak tersedia.")
            return True

        # --- Memory Engine v2: SIMPAN FAKTA ---
        # Pola: "ingat [key] adalah [value]"  atau  "ingat sesi [key] adalah [value]"
        if cmd.startswith("ingat ") and " adalah " in cmd:
            session_only = "sesi " in cmd[:15]  # "ingat sesi X adalah Y"
            # Hapus prefix
            stripped = cmd.replace("ingat sesi ", "", 1).replace("ingat ", "", 1)
            parts = stripped.split(" adalah ", 1)
            if len(parts) == 2:
                key   = parts[0].strip()
                value = parts[1].strip()
                self.remember(key, value, session_only=session_only)
                layer = "sesi ini" if session_only else "permanen"
                self.speak(f"Baik, saya ingat: {key} adalah {value}. Disimpan sebagai memori {layer}.")
            return True

        # --- Memory Engine v2: RECALL FAKTA ---
        # Pola: "apa itu [key]"  /  "kamu ingat [key]"  /  "ingat tentang [key]"
        for prefix in ["apa itu ", "kamu ingat ", "ingat tentang ", "apa yang kamu tahu tentang ",
                       "cari ingatan ", "recall "]:
            if cmd.startswith(prefix):
                key    = cmd.replace(prefix, "", 1).strip().rstrip("?")
                result = self.recall(key)
                if result:
                    self.speak(f"{key.capitalize()} adalah {result['value']}. "
                               f"Dicatat pada {result['created_human']}, "
                               f"layer {result['layer']}.")
                else:
                    self.speak(f"Saya tidak punya catatan tentang {key}, Pak.")
                return True

        # --- Memory Engine v2: LUPAKAN FAKTA ---
        # Pola: "lupakan [key]"  /  "hapus ingatan [key]"
        for prefix in ["lupakan ", "hapus ingatan "]:
            if cmd.startswith(prefix):
                key = cmd.replace(prefix, "", 1).strip()
                if self.forget(key):
                    self.speak(f"Ingatan tentang {key} telah saya hapus, Pak.")
                else:
                    self.speak(f"Tidak ada ingatan tentang {key} yang perlu dihapus.")
                return True

        # --- Memory Engine v2: LIST SEMUA FAKTA ---
        if any(k in cmd for k in ["tampilkan semua ingatan", "apa yang kamu ingat",
                                   "daftar ingatan", "list ingatan", "semua fakta"]):
            self.list_memories()
            return True

        # --- Memory Engine v2: BERSIHKAN FACTS ---
        if any(k in cmd for k in ["bersihkan fakta", "hapus semua fakta", "reset fakta"]):
            count = len(self._facts_persistent) + len(self._facts_session)
            self._facts_persistent.clear()
            self._facts_session.clear()
            self.save_facts()
            self.speak(f"{count} fakta telah dihapus dari Memory Engine, Pak.")
            return True

        return False  # Tidak ditangani → teruskan ke AI

    # =========================================================
    # ===              SYSTEM TOOLS                         ===
    # =========================================================

    def open_application(self, app_name):
        """Membuka aplikasi via shell."""
        try:
            subprocess.Popen(f"start {app_name}", shell=True)
            return True
        except Exception as e:
            print(f"[WARN] Tidak bisa membuka '{app_name}': {e}")
            return False

    def execute_command(self, command):
        """
        Menjalankan perintah shell dan mengembalikan output sebagai string.
        FIX: Method ini sebelumnya tidak ada → test_full.py crash.
        """
        try:
            result = subprocess.run(
                command,
                shell=True,
                capture_output=True,
                text=True,
                timeout=30,
                encoding='utf-8',
                errors='replace'
            )
            output = result.stdout.strip()
            if not output:
                output = result.stderr.strip()
            return output or "(Tidak ada output)"
        except subprocess.TimeoutExpired:
            return "Perintah timeout setelah 30 detik."
        except Exception as e:
            return f"Error menjalankan perintah: {e}"

    def get_system_status(self):
        """Melaporkan status CPU, RAM, dan Disk."""
        cpu  = psutil.cpu_percent(interval=1)
        ram  = psutil.virtual_memory()
        disk = psutil.disk_usage('C:\\')
        self.speak(
            f"Status sistem: CPU {cpu:.0f} persen, "
            f"memori {ram.percent:.0f} persen dari {ram.total // (1024**3)} GB, "
            f"disk C {disk.percent:.0f} persen terpakai."
        )

    def set_volume(self, level):
        """Mengatur volume sistem (0-100)."""
        level = max(0, min(100, level))
        try:
            from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
            from comtypes import CLSCTX_ALL
            devices   = AudioUtilities.GetSpeakers()
            interface = devices.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
            volume    = interface.QueryInterface(IAudioEndpointVolume)
            volume.SetMasterVolumeLevelScalar(level / 100.0, None)
        except Exception as e:
            print(f"[WARN] pycaw set volume gagal: {e}. Mencoba PowerShell...")
            try:
                ps_cmd = (
                    f"$obj = New-Object -ComObject WScript.Shell; "
                    f"$vol = [Math]::Round({level} * 655.35); "
                    f"(New-Object -ComObject WScript.Shell).SendKeys([char]173)"
                )
                # Gunakan nircmd jika tersedia, fallback ke PowerShell volume script
                subprocess.run(
                    f'powershell -Command "[audio]::Volume = {level/100}"',
                    shell=True, capture_output=True
                )
            except Exception as e2:
                print(f"[WARN] PowerShell volume juga gagal: {e2}")

    def take_screenshot(self):
        """Mengambil screenshot dan menyimpannya ke Desktop."""
        try:
            desktop  = os.path.join(os.path.expanduser("~"), "Desktop")
            filename = f"jarvis_screenshot_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
            filepath = os.path.join(desktop, filename)
            screenshot = pyautogui.screenshot()
            screenshot.save(filepath)
            self.speak(f"Screenshot disimpan di Desktop sebagai {filename}.")
        except Exception as e:
            print(f"[WARN] Screenshot gagal: {e}")
            self.speak("Maaf, gagal mengambil screenshot, Pak.")

    # =========================================================
    # ===             MEMORY MANAGEMENT                     ===
    # =========================================================

    def load_memory(self):
        """
        Memuat memory dari file JSON.

        FIX: Cek konsistensi system prompt. Jika berbeda (karena kode diupdate),
        memory lama yang mungkin mengandung echo/garbage akan direset otomatis.
        """
        if os.path.exists(self.memory_file):
            try:
                with open(self.memory_file, 'r', encoding='utf-8') as f:
                    loaded = json.load(f)

                # Validasi: system prompt di file harus sama dengan di config.py
                if (loaded
                        and loaded[0].get('role') == 'system'
                        and loaded[0].get('content') == SYSTEM_PROMPT):
                    self.chat_history = loaded
                    msg_count = len([m for m in loaded if m['role'] != 'system'])
                    print(f"[Sistem]: Memori dimuat — {msg_count} pesan riwayat.")
                    return
                else:
                    print("[Sistem]: System prompt berubah atau tidak cocok → reset memori otomatis.")
            except Exception as e:
                print(f"[WARN] Gagal membaca memori: {e} → reset memori.")

        # Fresh start
        self.chat_history = [{"role": "system", "content": SYSTEM_PROMPT}]
        self.save_memory()
        print("[Sistem]: Memori baru dibuat.")

    def save_memory(self):
        """Menyimpan memory ke file JSON."""
        try:
            with open(self.memory_file, 'w', encoding='utf-8') as f:
                json.dump(self.chat_history, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"[WARN] Gagal menyimpan memori: {e}")

    def _trim_memory(self):
        """
        Memangkas chat history agar tidak melebihi MAX_MEMORY_MESSAGES.
        Mencegah token overflow pada LLM.
        """
        system_msgs  = [m for m in self.chat_history if m['role'] == 'system']
        non_system   = [m for m in self.chat_history if m['role'] != 'system']
        if len(non_system) > MAX_MEMORY_MESSAGES:
            non_system = non_system[-MAX_MEMORY_MESSAGES:]
            self.chat_history = system_msgs + non_system
            print(f"[Sistem]: Memori dipangkas → {len(non_system)} pesan terakhir disimpan.")

    def reset_memory(self):
        """Reset semua riwayat percakapan ke kondisi awal."""
        self.chat_history = [{"role": "system", "content": SYSTEM_PROMPT}]
        self.save_memory()
        print("[Sistem]: Memori di-reset.")

    # =========================================================
    # ===              SECURITY & SKILLS                    ===
    # =========================================================

    def init_security(self):
        """Inisialisasi enkripsi Fernet untuk Jarvis Vault."""
        try:
            if not os.path.exists(self.key_file):
                key = Fernet.generate_key()
                with open(self.key_file, 'wb') as f:
                    f.write(key)
                print("[Sistem]: Kunci enkripsi baru dibuat.")
            with open(self.key_file, 'rb') as f:
                self.cipher = Fernet(f.read())
        except Exception as e:
            print(f"[WARN] Security init gagal: {e}")
            self.cipher = None

    def load_skills(self):
        """Memuat daftar skills Jarvis."""
        try:
            if not os.path.exists(self.skills_file):
                default_skills = {
                    "buka": "Membuka aplikasi sistem",
                    "git": "Kontrol repository GitHub",
                    "volume": "Mengatur suara laptop",
                    "enkripsi": "Mengunci file rahasia",
                    "audit": "Cek keamanan proyek",
                    "screenshot": "Mengambil tangkapan layar",
                    "status": "Cek status sistem CPU/RAM/Disk",
                    "baterai": "Cek status baterai laptop",
                    "waktu": "Menampilkan waktu dan tanggal"
                }
                with open(self.skills_file, 'w', encoding='utf-8') as f:
                    json.dump(default_skills, f, ensure_ascii=False, indent=2)
            with open(self.skills_file, 'r', encoding='utf-8') as f:
                self.skills = json.load(f)
            print(f"[Sistem]: {len(self.skills)} skill dimuat.")
        except Exception as e:
            print(f"[WARN] Load skills gagal: {e}")
            self.skills = {}

    # =========================================================
    # ===               HEARTBEAT                           ===
    # =========================================================

    def start_heartbeat(self, interval=60):
        """Memulai heartbeat di background thread."""
        if self._heartbeat_running:
            print("[Sistem]: Heartbeat sudah berjalan.")
            return
        self._heartbeat_running = True

        def heartbeat_loop():
            while self._heartbeat_running:
                # Tunggu interval dulu (baru bicara)
                for _ in range(interval * 10):
                    if not self._heartbeat_running:
                        return
                    time.sleep(0.1)
                if self._heartbeat_running and not self.is_speaking and not self.ask_ai_stream_active:
                    self.speak("Sistem online, Pak.", mode="online")

        threading.Thread(target=heartbeat_loop, daemon=True).start()
        print(f"[Sistem]: Heartbeat dimulai — interval {interval} detik.")

    def stop_heartbeat(self):
        """
        Menghentikan heartbeat thread.
        FIX: Method ini sebelumnya tidak ada → AttributeError saat 'hentikan heartbeat'.
        """
        self._heartbeat_running = False
        print("[Sistem]: Heartbeat dihentikan.")

    # =========================================================
    # ===               UTILITIES                           ===
    # =========================================================

    def get_time_greeting(self):
        """Mengembalikan sapaan berdasarkan jam saat ini."""
        h = datetime.datetime.now().hour
        if 5 <= h < 12:
            return "Selamat pagi"
        elif 12 <= h < 15:
            return "Selamat siang"
        elif 15 <= h < 18:
            return "Selamat sore"
        else:
            return "Selamat malam"

    # =========================================================
    # ===          MEMORY ENGINE v2                         ===
    # =========================================================
    #
    # Arsitektur berlapis (terinspirasi browser storage):
    #
    #  ┌─────────────────────────────────────────────────────┐
    #  │           MEMORY ENGINE v2 — Jarvis                 │
    #  ├──────────────────────┬──────────────────────────────┤
    #  │   Session Layer      │   Persistent Layer           │
    #  │  (RAM only)          │   (jarvis_facts.json)        │
    #  │  ≈ sessionStorage    │   ≈ localStorage             │
    #  │  Hilang saat restart │   Bertahan antar restart     │
    #  └──────────────────────┴──────────────────────────────┘
    #
    # Setiap fakta menyimpan: value, created, updated, layer, access_count
    # =========================================================

    def _init_memory_engine(self):
        """
        Inisialisasi Memory Engine v2.
        Dipanggil dari __init__.
        """
        self._facts_session    = {}   # Volatile: hilang saat restart (≈ sessionStorage)
        self._facts_persistent = {}   # Persistent: disimpan ke jarvis_facts.json (≈ localStorage)
        self.facts_file        = FACTS_FILE
        self.load_facts()
        total = len(self._facts_persistent)
        print(f"[Memory Engine v2]: Aktif — {total} fakta persisten dimuat.")

    def load_facts(self):
        """
        Memuat fakta persisten dari jarvis_facts.json.
        Fakta sesi tidak dimuat (sifatnya volatile).
        """
        base_dir   = os.path.dirname(os.path.abspath(__file__))
        facts_path = os.path.join(base_dir, self.facts_file)
        if os.path.exists(facts_path):
            try:
                with open(facts_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                self._facts_persistent = data.get('persistent', {})
            except Exception as e:
                print(f"[WARN] Memory Engine: gagal load facts: {e}")
                self._facts_persistent = {}
        else:
            self._facts_persistent = {}

    def save_facts(self):
        """
        Menyimpan fakta persisten ke jarvis_facts.json.
        Fakta sesi tidak disimpan (by design).
        """
        base_dir   = os.path.dirname(os.path.abspath(__file__))
        facts_path = os.path.join(base_dir, self.facts_file)
        try:
            payload = {
                "_info": "Jarvis Memory Engine v2 — Persistent Layer",
                "_updated": datetime.datetime.now().isoformat(),
                "persistent": self._facts_persistent
            }
            with open(facts_path, 'w', encoding='utf-8') as f:
                json.dump(payload, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"[WARN] Memory Engine: gagal save facts: {e}")

    def remember(self, key: str, value: str, session_only: bool = False):
        """
        Menyimpan fakta ke Memory Engine.

        Args:
            key         : Nama kunci fakta (case-insensitive)
            value       : Nilai/isi fakta
            session_only: True  → simpan di session layer saja (volatile)
                          False → simpan di persistent layer (≈ localStorage)

        Contoh:
            jarvis.remember("nama bos", "Pak Ahmad")
            jarvis.remember("meeting hari ini", "pukul 14:00", session_only=True)
        """
        key_norm = key.lower().strip()
        now_iso  = datetime.datetime.now().isoformat()
        now_human = datetime.datetime.now().strftime("%d %b %Y %H:%M")

        entry = {
            "value"        : value,
            "created"      : now_iso,
            "created_human": now_human,
            "updated"      : now_iso,
            "layer"        : "session" if session_only else "persistent",
            "access_count" : 0
        }

        if session_only:
            self._facts_session[key_norm] = entry
            print(f"[Memory Engine v2]: Session ← '{key_norm}' = '{value}'")
        else:
            # Jika sudah ada di session, naikkan ke persistent
            self._facts_session.pop(key_norm, None)
            # Pertahankan created jika update
            if key_norm in self._facts_persistent:
                entry["created"]       = self._facts_persistent[key_norm]["created"]
                entry["created_human"] = self._facts_persistent[key_norm]["created_human"]
                entry["access_count"]  = self._facts_persistent[key_norm].get("access_count", 0)
            self._facts_persistent[key_norm] = entry
            self.save_facts()
            print(f"[Memory Engine v2]: Persistent ← '{key_norm}' = '{value}'")

    def recall(self, key: str) -> dict | None:
        """
        Mengambil fakta dari Memory Engine.
        Cari di session layer dulu, lalu persistent layer.

        Returns:
            dict dengan field value, created_human, layer, access_count
            atau None jika tidak ditemukan.
        """
        key_norm = key.lower().strip()

        # Cek session layer dulu
        if key_norm in self._facts_session:
            entry = self._facts_session[key_norm]
            entry["access_count"] = entry.get("access_count", 0) + 1
            print(f"[Memory Engine v2]: Recall session ← '{key_norm}'")
            return entry

        # Cek persistent layer
        if key_norm in self._facts_persistent:
            entry = self._facts_persistent[key_norm]
            entry["access_count"] = entry.get("access_count", 0) + 1
            self.save_facts()  # Update access count
            print(f"[Memory Engine v2]: Recall persistent ← '{key_norm}'")
            return entry

        # Fuzzy search: cari key yang mengandung kata kunci
        for store in [self._facts_session, self._facts_persistent]:
            for stored_key, entry in store.items():
                if key_norm in stored_key or stored_key in key_norm:
                    entry["access_count"] = entry.get("access_count", 0) + 1
                    print(f"[Memory Engine v2]: Fuzzy recall '{stored_key}' untuk query '{key_norm}'")
                    return {**entry, "_matched_key": stored_key}

        return None

    def forget(self, key: str) -> bool:
        """
        Menghapus fakta dari Memory Engine (session + persistent).

        Returns:
            True jika ditemukan dan dihapus, False jika tidak ada.
        """
        key_norm = key.lower().strip()
        found    = False

        if key_norm in self._facts_session:
            del self._facts_session[key_norm]
            found = True
            print(f"[Memory Engine v2]: Forget session ← '{key_norm}'")

        if key_norm in self._facts_persistent:
            del self._facts_persistent[key_norm]
            self.save_facts()
            found = True
            print(f"[Memory Engine v2]: Forget persistent ← '{key_norm}'")

        return found

    def list_memories(self, verbose: bool = False):
        """
        Membacakan/menampilkan semua fakta yang tersimpan di Memory Engine.
        Verbal output: ringkasan singkat.
        Print output: tabel lengkap.
        """
        session_count    = len(self._facts_session)
        persistent_count = len(self._facts_persistent)
        total            = session_count + persistent_count

        print("\n" + "─" * 60)
        print(f"  MEMORY ENGINE v2 — {total} Fakta Tersimpan")
        print("─" * 60)

        if persistent_count > 0:
            print(f"  [PERSISTENT — {persistent_count} fakta] (bertahan antar restart)")
            for key, entry in self._facts_persistent.items():
                ac = entry.get('access_count', 0)
                print(f"    • {key:25s} = {entry['value']}")
                if verbose:
                    print(f"      Dicatat: {entry.get('created_human','?')} | Diakses: {ac}x")

        if session_count > 0:
            print(f"  [SESSION — {session_count} fakta] (hilang saat restart)")
            for key, entry in self._facts_session.items():
                print(f"    • {key:25s} = {entry['value']}")

        print("─" * 60 + "\n")

        # TTS: ringkasan singkat
        if total == 0:
            self.speak("Memory Engine kosong. Belum ada fakta yang tersimpan, Pak.")
        elif total == 1:
            # Baca satu-satunya fakta
            if self._facts_persistent:
                k, v = next(iter(self._facts_persistent.items()))
                self.speak(f"Ada satu fakta: {k} adalah {v['value']}.")
            else:
                k, v = next(iter(self._facts_session.items()))
                self.speak(f"Ada satu fakta sesi: {k} adalah {v['value']}.")
        else:
            # Sebutkan beberapa pertama
            all_keys = list(self._facts_persistent.keys()) + list(self._facts_session.keys())
            preview  = ", ".join(all_keys[:4])
            suffix   = f" dan {total - 4} lainnya" if total > 4 else ""
            self.speak(
                f"Memory Engine menyimpan {persistent_count} fakta permanen "
                f"dan {session_count} fakta sesi. "
                f"Antara lain: {preview}{suffix}."
            )

    def inject_facts_to_context(self) -> str:
        """
        Menghasilkan string ringkasan fakta untuk disuntikkan ke chat context.
        Berguna agar AI mengetahui fakta yang telah disimpan user.

        Returns:
            String multi-baris ringkasan fakta, atau '' jika kosong.
        """
        total = len(self._facts_persistent) + len(self._facts_session)
        if total == 0:
            return ""

        lines = ["[Fakta yang diingat Jarvis:"]
        for key, entry in self._facts_persistent.items():
            lines.append(f"  - {key}: {entry['value']}")
        for key, entry in self._facts_session.items():
            lines.append(f"  - {key} (sesi): {entry['value']}")
        lines.append("]")
        return "\n".join(lines)

    def capture_and_describe_camera(self):
        """
        Membuka kamera, merekam frame, menampilkan window dengan HUD scanning selama beberapa detik,
        mengambil frame bersih, menyandikan ke base64, lalu mendeskripsikannya menggunakan LLM.
        """
        try:
            import cv2
            import numpy as np
            import base64
        except ImportError as e:
            msg = f"Kamera tidak tersedia karena library pendukung tidak lengkap: {e}"
            print(f"[WARN] {msg}")
            self.speak(msg)
            return msg

        # 1. Buka kamera (default webcam index 0)
        cap = cv2.VideoCapture(0)
        if not cap.isOpened():
            msg = "Maaf Pak, saya tidak dapat membuka atau mengakses kamera laptop Anda."
            print(f"[WARN] {msg}")
            self.speak(msg)
            return msg

        self.speak("Membuka kamera, mohon tunggu sebentar.")
        print("[Jarvis]: Mengaktifkan kamera...")

        frame = None
        # Membaca beberapa frame awal agar kamera fokus/auto-exposure menyesuaikan
        for i in range(15):
            ret, temp_frame = cap.read()
            if not ret:
                break
            frame = temp_frame

            # Tambahkan visual HUD hijau ala Jarvis di window
            hud_frame = frame.copy()
            h, w, _ = hud_frame.shape
            
            # Target crosshair di tengah
            cv2.rectangle(hud_frame, (w//4, h//4), (3*w//4, 3*h//4), (0, 255, 0), 2)
            cv2.line(hud_frame, (w//2 - 20, h//2), (w//2 + 20, h//2), (0, 255, 0), 2)
            cv2.line(hud_frame, (w//2, h//2 - 20), (w//2, h//2 + 20), (0, 255, 0), 2)
            
            # Status teks
            cv2.putText(hud_frame, "JARVIS SYSTEM: ACTIVE SCANNING...", (20, 40),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
            cv2.putText(hud_frame, f"FRAME CAPTURE IN: {15 - i}", (20, h - 20),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 1)

            cv2.imshow("Jarvis Vision Core", hud_frame)
            if cv2.waitKey(40) & 0xFF == 27: # Tekan ESC untuk batal
                print("[Sistem]: Pengambilan kamera dibatalkan oleh user.")
                break

        # Matikan kamera
        cap.release()
        
        # Biarkan jendela terbuka sebentar dengan pesan LOCK
        if frame is not None:
            lock_frame = frame.copy()
            h, w, _ = lock_frame.shape
            cv2.rectangle(lock_frame, (w//4, h//4), (3*w//4, 3*h//4), (0, 0, 255), 2)
            cv2.putText(lock_frame, "TARGET LOCK - SENDING TO INTEL ENGINE", (20, 40),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)
            cv2.imshow("Jarvis Vision Core", lock_frame)
            cv2.waitKey(800)

        cv2.destroyAllWindows()

        if frame is None:
            msg = "Gagal mengambil gambar dari kamera."
            self.speak(msg)
            return msg

        # 2. Encode gambar ke base64
        _, buffer = cv2.imencode('.jpg', frame)
        img_base64 = base64.b64encode(buffer).decode('utf-8')

        # 3. Kirim ke LLM untuk dideskripsikan
        self.speak("Saya sedang menganalisis gambar tersebut.")
        desc = self.analyze_image_via_llm(img_base64)
        self.speak(desc)
        return desc

    def analyze_image_via_llm(self, base64_image):
        """Mengirim base64 gambar ke model AI via completions endpoint."""
        url = f"{ROUTER_BASE_URL}/chat/completions"
        headers = {"Authorization": f"Bearer {ROUTER_API_KEY}"}
        
        payload = {
            "model": LLM_MODEL,
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "text",
                            "text": "Deskripsikan apa yang Anda lihat melalui kamera laptop pengguna ini secara ringkas, sopan, dan dalam Bahasa Indonesia yang mengalir."
                        },
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:image/jpeg;base64,{base64_image}"
                            }
                        }
                    ]
                }
            ],
            "stream": False
        }

        try:
            print("[Jarvis]: Menganalisis gambar...")
            response = requests.post(url, headers=headers, json=payload, timeout=40)
            response.raise_for_status()
            data = response.json()
            return data['choices'][0]['message']['content'].strip()
        except Exception as e:
            print(f"[WARN] Error analisis gambar AI: {e}")
            return "Maaf Pak, saya gagal menganalisis gambar dari kamera karena kendala teknis pada model vision saya."

    def execute_actions(self, text):
        """Mencari tag <action ... /> dan mengeksekusinya berurutan."""
        action_pattern = re.compile(r'<action\s+([^>]+)/>')
        matches = action_pattern.findall(text)

        if not matches:
            return

        print(f"\n[Sistem]: Mendeteksi {len(matches)} aksi otomatis dari Jarvis...")
        for match in matches:
            # Parse atribut key="value"
            attrs = {}
            attr_pattern = re.compile(r'(\w+)="([^"]*)"')
            for k, v in attr_pattern.findall(match):
                attrs[k] = v

            action_type = attrs.get('type')
            if not action_type:
                continue

            print(f" -> Mengeksekusi aksi: {action_type} (param: {attrs})")
            try:
                if action_type == "click":
                    x = int(attrs.get('x', 0))
                    y = int(attrs.get('y', 0))
                    pyautogui.click(x, y)
                elif action_type == "double_click":
                    x = int(attrs.get('x', 0))
                    y = int(attrs.get('y', 0))
                    pyautogui.doubleClick(x, y)
                elif action_type == "move":
                    x = int(attrs.get('x', 0))
                    y = int(attrs.get('y', 0))
                    pyautogui.moveTo(x, y)
                elif action_type == "type":
                    txt = attrs.get('text', '')
                    pyautogui.write(txt, interval=0.03)
                elif action_type == "press":
                    key = attrs.get('key', '')
                    if '+' in key:
                        keys = key.split('+')
                        pyautogui.hotkey(*keys)
                    else:
                        pyautogui.press(key)
                elif action_type == "describe_camera":
                    self.capture_and_describe_camera()
                elif action_type == "run_command":
                    cmd = attrs.get('cmd', '')
                    output = self.execute_command(cmd)
                    print(f"    [Shell Output]: {output}")
                elif action_type == "screenshot":
                    self.take_screenshot()
                
                # Berikan jeda kecil antar aksi agar lebih natural
                time.sleep(0.3)
            except Exception as e:
                print(f"[WARN] Aksi {action_type} gagal dieksekusi: {e}")

    # =========================================================
    # ===           REAL-TIME VISION ENGINE                 ===
    # =========================================================

    def start_realtime_vision(self, interval: int = None):
        """
        Memulai mode visi real-time:
          - Membuka kamera dalam thread terpisah (daemon)
          - Menampilkan jendela HUD OpenCV terus-menerus (live feed)
          - Setiap `interval` detik, mengirim frame ke AI untuk dianalisis
          - Analisis AI berjalan async agar tidak memblok HUD atau listener
          - Berhenti saat stop_realtime_vision() dipanggil atau ESC ditekan
        """
        try:
            import cv2
            import base64
            import numpy as np
        except ImportError as e:
            self.speak(f"Maaf, library kamera tidak tersedia: {e}")
            return

        if self._vision_running:
            print("[Sistem]: Visi real-time sudah berjalan.")
            return

        if interval is not None:
            self._vision_interval = interval

        self._vision_running = True
        print(f"[Jarvis]: Mode visi real-time AKTIF (analisis setiap {self._vision_interval} detik)")

        def _vision_loop():
            cap = cv2.VideoCapture(0)
            if not cap.isOpened():
                self.speak("Maaf Pak, kamera tidak bisa dibuka untuk mode real-time.")
                self._vision_running = False
                return

            # Resolusi awal kamera
            cap.set(cv2.CAP_PROP_FRAME_WIDTH,  640)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

            last_analysis_time = 0
            frame_count        = 0
            current_description = "Memulai analisis..."
            analysis_pending    = False

            def _run_analysis_async(b64_frame):
                """Kirim ke AI di thread terpisah agar HUD tidak lag."""
                nonlocal current_description, analysis_pending
                try:
                    desc = self.analyze_image_via_llm(b64_frame)
                    current_description = desc

                    # Ucapkan deskripsi hanya jika tidak sedang bicara
                    if not self.is_speaking:
                        # Potong deskripsi agar tidak terlalu panjang untuk TTS
                        tts_desc = desc if len(desc) < 250 else desc[:250] + "..."
                        self.speak(tts_desc)
                except Exception as e:
                    print(f"[WARN] Analisis real-time gagal: {e}")
                    current_description = "Analisis gagal — coba lagi."
                finally:
                    analysis_pending = False

            # ── Warna HUD ──────────────────────────────────
            GREEN     = (0, 255, 0)
            CYAN      = (255, 220, 0)
            RED       = (0, 60, 255)
            WHITE     = (255, 255, 255)
            DIM_GREEN = (0, 160, 0)
            BG_ALPHA  = 0.35   # Transparansi overlay

            while self._vision_running:
                ret, frame = cap.read()
                if not ret:
                    print("[WARN] Frame kamera gagal dibaca — mencoba lagi...")
                    time.sleep(0.1)
                    continue

                frame_count += 1
                now = time.time()
                h, w, _ = frame.shape

                # ── Analisis periodik ──────────────────────
                if (now - last_analysis_time) >= self._vision_interval and not analysis_pending:
                    analysis_pending   = True
                    last_analysis_time = now
                    _, buf = cv2.imencode('.jpg', frame, [cv2.IMWRITE_JPEG_QUALITY, 70])
                    b64 = base64.b64encode(buf).decode('utf-8')
                    t = threading.Thread(target=_run_analysis_async, args=(b64,), daemon=True)
                    t.start()

                # ── Buat overlay layer gelap semi-transparan ──
                overlay = frame.copy()

                # Baris data atas
                cv2.rectangle(overlay, (0, 0), (w, 52), (0, 0, 0), -1)

                # Baris status bawah
                cv2.rectangle(overlay, (0, h - 85), (w, h), (0, 0, 0), -1)

                cv2.addWeighted(overlay, BG_ALPHA, frame, 1 - BG_ALPHA, 0, frame)

                # ── Judul HUD ──────────────────────────────
                cv2.putText(frame, "JARVIS VISION CORE  [REALTIME]", (12, 22),
                            cv2.FONT_HERSHEY_DUPLEX, 0.65, GREEN, 1, cv2.LINE_AA)

                # ── Waktu UTC ──────────────────────────────
                ts = datetime.datetime.utcnow().strftime("UTC %H:%M:%S")
                cv2.putText(frame, ts, (w - 160, 22),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.5, CYAN, 1, cv2.LINE_AA)

                # ── FPS kira-kira (dari nomor frame) ──────
                fps_text = f"FRAME #{frame_count:05d}"
                cv2.putText(frame, fps_text, (12, 44),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.4, DIM_GREEN, 1, cv2.LINE_AA)

                # ── Status analisis ────────────────────────
                status = "ANALYSING..." if analysis_pending else f"NEXT SCAN: {max(0, int(self._vision_interval - (now - last_analysis_time)))}s"
                status_color = RED if analysis_pending else GREEN
                cv2.putText(frame, status, (w - 180, 44),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.42, status_color, 1, cv2.LINE_AA)

                # ── Target crosshair tengah ────────────────
                cx, cy = w // 2, h // 2
                cv2.line(frame, (cx - 30, cy), (cx + 30, cy), GREEN, 1, cv2.LINE_AA)
                cv2.line(frame, (cx, cy - 30), (cx, cy + 30), GREEN, 1, cv2.LINE_AA)
                cv2.circle(frame, (cx, cy), 50, DIM_GREEN, 1, cv2.LINE_AA)
                cv2.circle(frame, (cx, cy), 80, DIM_GREEN, 1, cv2.LINE_AA)

                # ── Kotak pojok (corner bracket) ──────────
                L = 20  # Panjang bracket
                TH = 2  # Tebal bracket
                MARGIN = 8
                pts = [
                    ((MARGIN, MARGIN), (MARGIN + L, MARGIN), (MARGIN, MARGIN + L)),           # Kiri atas
                    ((w - MARGIN, MARGIN), (w - MARGIN - L, MARGIN), (w - MARGIN, MARGIN + L)), # Kanan atas
                    ((MARGIN, h - MARGIN), (MARGIN + L, h - MARGIN), (MARGIN, h - MARGIN - L)), # Kiri bawah
                    ((w - MARGIN, h - MARGIN), (w - MARGIN - L, h - MARGIN), (w - MARGIN, h - MARGIN - L)), # Kanan bawah
                ]
                for corner in pts:
                    cv2.line(frame, corner[0], corner[1], GREEN, TH, cv2.LINE_AA)
                    cv2.line(frame, corner[0], corner[2], GREEN, TH, cv2.LINE_AA)

                # ── Teks deskripsi AI (word-wrap) ──────────
                desc_lines = []
                words = current_description.split()
                line  = ""
                MAX_CHARS_PER_LINE = 72
                for word in words:
                    if len(line) + len(word) + 1 <= MAX_CHARS_PER_LINE:
                        line += (" " if line else "") + word
                    else:
                        desc_lines.append(line)
                        line = word
                if line:
                    desc_lines.append(line)

                # Tampilkan maks 3 baris deskripsi di panel bawah
                y_offset = h - 78
                for dl in desc_lines[:3]:
                    cv2.putText(frame, dl, (10, y_offset),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.42, WHITE, 1, cv2.LINE_AA)
                    y_offset += 22

                # ── Petunjuk keluar ────────────────────────
                cv2.putText(frame, "ESC / tutup kamera = stop", (10, h - 8),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.38, DIM_GREEN, 1, cv2.LINE_AA)

                cv2.imshow("Jarvis Vision Core  [REALTIME]", frame)

                # Keluar jika ESC ditekan dari window
                key = cv2.waitKey(30) & 0xFF
                if key == 27:
                    print("[Jarvis]: Visi real-time dihentikan via tombol ESC.")
                    self._vision_running = False
                    break

            cap.release()
            cv2.destroyAllWindows()
            print("[Jarvis]: Kamera real-time ditutup.")

        self._vision_thread = threading.Thread(target=_vision_loop, name="JarvisVision", daemon=True)
        self._vision_thread.start()

    def stop_realtime_vision(self):
        """Menghentikan loop visi real-time dengan aman."""
        if not self._vision_running:
            print("[Sistem]: Visi real-time tidak sedang berjalan.")
            return
        self._vision_running = False
        # Thread daemon akan berhenti sendiri saat flag false; kita tunggu sebentar
        if self._vision_thread and self._vision_thread.is_alive():
            self._vision_thread.join(timeout=3.0)
        print("[Sistem]: Visi real-time telah dihentikan.")


