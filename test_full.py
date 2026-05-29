import sys
sys.stdout.reconfigure(encoding='utf-8')

from tools import JarvisTools

jarvis = JarvisTools()

print("="*60)
print("TEST 1: Jarvis berbicara dengan personality lebih natural")
print("="*60)
jarvis.speak("Halo! Aku Jarvis, asisten pribadi Anda. Apa kabar hari ini? Ada yang bisa saya bantu?")

print("\n" + "="*60)
print("TEST 2: Tanya AI dengan prompt lebih natural")
print("="*60)
response = jarvis.ask_ai("Halo Jarvis, siapa nama Anda dan apa yang bisa Anda lakukan?")
print(f"AI Response: {response}")
jarvis.speak(response)

print("\n" + "="*60)
print("TEST 3: Menjalankan perintah terminal")
print("="*60)
output = jarvis.execute_command("echo Hello from Terminal!")
print(f"Output: {output}")
jarvis.speak(f"Terminal output: {output}")

print("\n" + "="*60)
print("TEST SELESAI - Jarvis siap digunakan!")
print("="*60)
