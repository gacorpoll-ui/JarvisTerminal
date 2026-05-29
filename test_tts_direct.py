import sys
sys.stdout.reconfigure(encoding='utf-8')

from tools import JarvisTools

jarvis = JarvisTools()

# Test TTS dengan suara baru
jarvis.speak("Halo Pak, saya Jarvis, asisten pribadi Anda. Siap membantu dengan apa pun yang Anda butuhkan.")
print("\n[Test Selesai] TTS Edge-Ardi Neural berhasil dijalankan!")
