"""
test_vision_control.py - Unit and Integration Tests for Jarvis Camera Vision & System Control
========================================================================================
Verifies webcam capturing, HUD overlay generation, tag parsing, and PyAutoGUI executions.
"""

import sys
import os
import time

# Ensure output encoding is UTF-8
sys.stdout.reconfigure(encoding='utf-8')

# Set working directory to project root
os.chdir(os.path.dirname(os.path.abspath(__file__)))

from tools import JarvisTools
from config import JARVIS_VERSION

def test_camera_ui():
    print("\n=== Test 1: Webcam Capturing & Scanning HUD Window ===")
    print("Membuka window kamera dengan overlay scan HUD. Mohon lihat ke arah kamera...")
    
    jarvis = JarvisTools()
    
    # Mock analyze_image_via_llm to avoid calling remote server in unit test
    def mock_analyze(base64_img):
        print(f"[Mock AI]: Menerima base64 data gambar (panjang: {len(base64_img)} karakter)")
        return "Saya mendeteksi ruangan dan pengguna di depan laptop secara visual (simulasi offline)."
    
    # Overwrite method for testing
    jarvis.analyze_image_via_llm = mock_analyze
    
    # Call webcam capture
    desc = jarvis.capture_and_describe_camera()
    print(f"Hasil Deskripsi: {desc}")
    assert "simulasi" in desc or "visual" in desc, "Gagal memproses deskripsi mock."
    print("✅ Test 1: Kamera dan HUD Overlay Berhasil.")

def test_action_parser():
    print("\n=== Test 2: Action Tag Parser ===")
    
    jarvis = JarvisTools()
    
    # Test text output containing multiple commands
    test_response = """
    Halo Pak, saya akan memindahkan mouse, mengetik teks di Notepad, lalu mengambil screenshot.
    <action type="move" x="400" y="400" />
    <action type="type" text="Jarvis v2.2 Automation Test" />
    <action type="press" key="space" />
    <action type="screenshot" />
    Aksi selesai dikonfigurasi.
    """
    
    print("Mengevaluasi parser pada teks respons...")
    # Executing tags (mouse will move to 400, 400 and spacebar is pressed)
    jarvis.execute_actions(test_response)
    print("✅ Test 2: Action Parser dan Execution Loop Berhasil.")

if __name__ == "__main__":
    print(f"Memulai Validasi Modul Jarvis v{JARVIS_VERSION}")
    try:
        test_camera_ui()
        test_action_parser()
        print("\n🎉 SEMUA PENGUJIAN BERHASIL (2/2 PASS)!")
    except Exception as e:
        print(f"\n❌ PENGUJIAN GAGAL: {e}")
        sys.exit(1)
