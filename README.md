<div align="center">

# 🧠 TaliGent NextGen

**English** | [العربية](README.ar.md)

<br>

![TaliGent NextGen Banner](repository-open-graph-template.png)


<br>


**TaliGent** is a local-first desktop AI agent for Windows. It pairs an async Python backend with an Electron and React glass UI, combining Windows UI Automation, screen vision, scoped file/terminal tools, and a WhatsApp bridge so you can run tasks from your desktop or trigger them remotely from your phone.

### 🎬 Watch TaliGent in Action (Under 1 Minute)
[https://github.com/user-attachments/assets/43c8da0a-53a4-4843-a99c-7ff9a2624990](https://github.com/user-attachments/assets/6f6c0406-3b08-4d7a-ab11-a5f3f134eff1)

</div>


---



## How It Works

Many desktop agents rely exclusively on continuous screenshot loops and simulated mouse clicks, which wastes context tokens and breaks easily when windows move. TaliGent takes a hybrid approach:

- **UI Automation first (`uiautomation`):** Inspects the native Windows accessibility tree (`read_page_source`, `invoke_element`, `set_element_value`) to click buttons and fill inputs directly without moving the mouse cursor or sending screenshots.
- **Visual fallback (`SafiGrid Vision`):** Switches to screen capture and coordinate grounding when interacting with custom-rendered canvases or non-standard UIs.
- **Execution control:** Supports mid-task steering (`/steer`) to adjust instructions without restarting a run, context compaction (`/compact`) for long sessions, a duplicate-action guard to stop repetitive failure loops, and background watchers for long GPU/media jobs (such as local ComfyUI workflows).
- **Self-extending tools & local memory (`BrainDB`):** Stores verified multi-step workflows, error fixes, and runtime-created Python tools (`create_skill`) inside a portable local SQLite + FTS5 database (`data/taligent_brain.db`).

---

## Open-Core Overview

This repository contains **TaliGent Core**, the open-source edition designed to provide a complete daily driver out of the box. Advanced voice cloning and pre-distilled knowledge bundles are maintained as optional **TaliGent Pro** modular extensions.

| Area | TaliGent Core (Open Source — This Repo) | TaliGent Pro (Optional Extensions) |
| :--- | :--- | :--- |
| **Desktop Interface** | Full Electron Aero Glass UI, animated desktop mascot, Assistant Studio, custom Souls, and AR / EN / DE localization | Included |
| **Agent Engine & Safety** | Plan-then-execute loop, `/steer`, context compaction, `create_skill`, workspace folder isolation, granular permissions, and long-task watchers | Included |
| **System & Vision Control** | Windows UIA, SafiGrid vision, mouse/keyboard/window control, PowerShell execution, ComfyUI & MCP integration | Included |
| **AI Providers** | All local (`LM Studio`, `Ollama`) and OpenAI-compatible cloud providers (`OpenAI`, `Gemini`, `Claude`, `DeepSeek`, `OpenRouter`, `Groq`, etc.) | Included |
| **WhatsApp Bridge** | QR device linking, text commands, document/image/screenshot transfer, incoming voice note transcription, customizable reply headers, and fast `Edge-TTS` voice replies | Adds `ElevenLabs HD` cloud voices and offline local voice cloning (`XTTS-v2`) |
| **Voice Studio** | Standalone web UI (`127.0.0.1:4350`) + standard `MCP` stdio server with multilingual `Edge-TTS` | Unlocks `ElevenLabs HD` and local `XTTS-v2` cloning tabs |
| **BrainDB** | Full `SQLite + FTS5` engine that learns from your own runs and custom skills | Pre-distilled domain packs (50+ verified playbooks, error fixes, and composite skills) |

---

## Getting Started

### Prerequisites
- **Windows 10 or 11**
- **Python 3.11+**
- **Node.js 20+** (used to build the React frontend and run the Baileys WhatsApp bridge)
- **FFmpeg** *(optional, used to encode WhatsApp voice notes as OGG Opus)*

### 1. Installation
```powershell
git clone https://github.com/safwan-nj/TaliGent-NextGen-Core.git
cd TaliGent-NextGen-Core

# Install Python dependencies
pip install -r requirements.txt

# Install and build the Web UI
cd web_ui
npm install
npm run build
cd ..

# (Optional) Install WhatsApp bridge dependencies
cd connectors/whatsapp/bridge
npm install
cd ../../..
```

### 2. Run the Desktop App
```bat
run_desktop.bat
```
Or directly with Python:
```powershell
python run_desktop.py
```
The launcher checks required dependencies, starts the WebSocket backend on `ws://127.0.0.1:8765`, serves the built UI, and opens the Electron desktop windows.

### 3. Run the CLI
```bat
run_cli.bat
```
The CLI runs on the same `CoreEngine` and `ToolRegistry` as the desktop app. See [CLI_HELP.md](CLI_HELP.md) for startup flags and slash commands (`/provider`, `/model`, `/workspace`, `/security`, `/steer`, `/compact`).

### 4. Run Standalone Voice Studio
```bat
voice_studio\Start-VoiceStudio.bat
```
Opens at `http://127.0.0.1:4350`. An MCP server is also available at [voice_studio/mcp_server.py](voice_studio/mcp_server.py) for connecting external MCP clients.

---

## Repository Layout

```text
TaliGent-NextGen-Core/
├── core/                  # CoreEngine, orchestrator, WebSocket bus, permissions, BrainDB, feature flags
├── tools/                 # OS, file, window, input, clipboard, and runtime skill creation tools
├── vision/                # Screen capture and visual element detection
├── connectors/            # WhatsApp (Baileys Node.js bridge) and Telegram connectors
├── voice_studio/          # Standalone TTS web server and MCP stdio server
├── web_ui/                # React + Vite frontend and Electron desktop wrapper
├── config/                # Default YAML config and clean JSON templates (config/templates/)
├── assets/                # Application icons, mascot characters, and UI audio cues
├── headless_server.py     # Standalone WebSocket backend entrypoint
├── run_desktop.py         # Interactive desktop launcher
├── cli_launcher.py        # Terminal CLI entrypoint
└── doctor.py              # Environment diagnostics and dependency repair script
```

---

## Configuration & Privacy

All mutable user data—including chat sessions, API keys, WhatsApp Web session credentials, and your local `taligent_brain.db`—is stored locally under `data/` and `.taligent/`, both of which are ignored by Git. Clean reference templates are provided in [config/templates/](config/templates/).

---

## Author

Created and maintained by **Safwan Al Najjar (SAFI)** — [@safwan-nj](https://github.com/safwan-nj)
