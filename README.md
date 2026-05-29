# ⚙️ JARVIS TERMINAL & HOLOGRAPHIC SATELLITE HUD
> **"Welcome home, sir."** — A futuristic, voice-controlled, and vision-empowered desktop assistant equipped with active cybernetic monitoring and orbital telemetry mapping.

<div align="center">

[![Python Version](https://img.shields.io/badge/python-3.8%2B-blue?style=for-the-badge&logo=python&logoColor=yellow)](https://www.python.org/)
[![License](https://img.shields.io/badge/license-MIT-green?style=for-the-badge)](https://opensource.org/licenses/MIT)
[![OpenCV](https://img.shields.io/badge/OpenCV-v4.x-orange?style=for-the-badge&logo=opencv&logoColor=white)](https://opencv.org/)
[![Status](https://img.shields.io/badge/STATUS-ACTIVE-cyan?style=for-the-badge)](https://github.com/)

</div>

```text
      __ ___     ____     __  __ ____ ___    _____ 
  __ / // _ |   / __ \   / / / //  _// _ \  / ___/ 
 / // // __ |  / /_/ /  / /_/ /_/ /_/ // / _\ \    
 \___//_/ |_| /_/ \_\   \____//___//____/ /___/    
                                                    
          [ PERSONAL TERMINAL HUD CORE v2.2.0 ]
```

---

## 🌌 Project Overview
**Jarvis** is a split-architecture terminal voice assistant and holographic monitoring console. It brings a sci-fi workspace to life by integrating natural voice interactions, continuous real-time vision, robotic system controls, and a fully interactive orbital tracker dashboard.

### 🛰️ Module 1: Holographic Satellite Tracker (Web HUD)
A high-tech, futuristic web-based orbital map designed to track spacecraft telemetry in real-time.
* **Real-time Orbital Propagation**: Uses the high-fidelity `SGP4` engine via `satellite.js` to calculate satellite locations using current TLE data.
* **Cyberpunk Blueprint Map**: Fully stylized glow-themed world map featuring range contours, footprints, and projected ground tracks.
* **Azimuth-Elevation-Range Telemetry**: Calculates exact angular alignments and ranges relative to your ground station, showing real-time **AOS** (Acquisition of Signal) and **LOS** (Loss of Signal) metrics.
* **Web Audio UI Synthesizer**: Procedurally generates futuristic sonar pings, clicks, alarm sirens, and alerts using the native Web Audio API (no external asset dependencies!).

### 📷 Module 2: Cyber HUD Camera Vision (Offline & Real-Time)
* **Single-Shot Snapshot Analysis**: Jarvis flashes a tactical targeting overlay for 1.5 seconds, snaps a frame, and describes the scene through advanced multimodal analysis.
* **Live Cyber-HUD Vision Loop**: A continuous, multithreaded monitoring mode with a gorgeous neon HUD overlay displaying a live UTC clock, frame counters, dynamic AI telemetry description boxes, and active scan countdown trackers.
* **Non-blocking Execution**: AI visual processing runs in independent background threads to completely avoid live camera stuttering or lag.

### ⌨️ Module 3: Robotic System Control Integration
* **Simulated Mouse & Keyboard**: Jarvis executes physical computer commands automatically by simulating clicks, movement, keystroke typing, and shortcuts (e.g. `ctrl+s`, `win+r`).
* **XML Action Parsing**: Features an intelligent action runner parsing custom response tags like `<action type="click" x="500" y="500" />` to execute system automations seamlessly.

### 🧠 Module 4: Memory Engine v2 (Layered storage)
* **Session Storage**: Fast-access active memory for conversational contextual awareness.
* **Persistent Storage**: Layered database storing persistent facts ("remember X is Y") that survive application reboots.

---

## 🛠️ Architecture & Tech Stack
* **Language**: Python 3.8+ (Core), JavaScript/HTML/CSS (Web Hologram HUD)
* **Computer Vision**: `OpenCV-Python`
* **Robotics & Automation**: `PyAutoGUI`
* **Text-To-Speech (Layered Fallback)**:
  1. High-fidelity Cloud Speech Engine (API)
  2. Offline `Piper` Voice (`alan.onnx` neural model)
  3. Native `pyttsx3` offline framework
* **Speech Recognition**: SpeechRecognition framework with adjustable ambient noise baseline calibrators.
* **Web Mapping**: Leaflet.js with custom glowing CSS SVG filter overlays.

---

## 🚀 Quick Start & Installation

### 1. Clone & Set Up Directory
```powershell
git clone https://github.com/YOUR_USERNAME/JarvisTerminal.git
cd JarvisTerminal
```

### 2. Configure Virtual Environment
```powershell
# Create environment
python -m venv venv

# Activate environment
.\venv\Scripts\Activate.ps1
```

### 3. Install Dependencies
```powershell
pip install -r requirements.txt
```
*(Dependencies: `opencv-python`, `pyautogui`, `pyttsx3`, `pygame`, `speechrecognition`, `sounddevice`, `soundfile`, `cryptography`, `psutil`, `requests`)*

### 4. Configuration Settings
Create a `config.py` file or update the existing one with your API credentials:
```python
ROUTER_BASE_URL  = "https://api.your-router-proxy.com"
ROUTER_API_KEY   = "YOUR_SECURE_API_KEY"
LLM_MODEL        = "your-multimodal-vision-model"
```

---

## 🎮 How to Operate

### Start the Terminal Assistant
```powershell
.\venv\Scripts\python.exe jarvis.py
```

### Start the Holographic Orbital HUD Server
```powershell
python -m http.server 8080
```
Open **`http://localhost:8080`** in your browser to view the Satellite HUD map console.

---

## 🗣️ Voice & System Commands Reference

| Category | Voice Keyword / Command | Action / Response |
| :--- | :--- | :--- |
| **System** | `"status sistem"` | Speaks active CPU, RAM, and Disk metrics. |
| **System** | `"buka [notepad / chrome / task manager]"` | Launches target desktop applications locally. |
| **System** | `"atur volume [0-100]"` | Modifies system sound level immediately. |
| **System** | `"screenshot"` | Captures screen and saves locally. |
| **Camera** | `"buka kamera"` | Snaps a quick photo and describes it. |
| **Visi Real-Time**| `"lihat saya" / "pantau saya"` | Activates live HUD tracking camera window. |
| **Visi Real-Time**| `"matikan kamera"` or press `ESC` | Closes camera feed cleanly. |
| **Memory v2** | `"ingat [x] adalah [y]"` | Saves persistent fact. |
| **Memory v2** | `"apa itu [x]"` | Recalls persistent fact. |
| **Exit** | `"keluar" / "matikan sistem"` | Shuts down Jarvis systems. |

---

## 🔒 Security & Safe Operation
1. **PyAutoGUI Failsafe Enabled**: If automated actions ever run out of control, **slam the mouse cursor to any of the 4 corners of your screen** to instantly kill keyboard and mouse automation execution.
2. **Encryption Keys**: The security cryptographic key `jarvis_vault.key` is generated locally and **should never** be uploaded to public repositories.

---

<div align="center">

*Design inspired by modern HUD aesthetics. Developed with 💙 by Antigravity.*

</div>
