# 🧠 TaliGent NextGen — The Self-Evolving Local Autonomous Agent OS

> **Stop babysitting your AI agents.** TaliGent is a next-generation autonomous desktop agent engineered to eliminate context drift, VRAM crashes, and infinite error loops—giving local models the reliability of frontier cloud systems.

[![License](https://shields.io)](#)
[![Local AI](https://shields.io)](#)
[![Platform](https://shields.io)](#)

---

## 🔥 Why TaliGent? (The Problem We Solved)

Most open-source AI agents fail on long, multi-step tasks. They lose track of files, get stuck repeating the same broken action, crash your GPU VRAM, or waste thousands of tokens taking screenshots just to click a simple button.

**TaliGent fixes the architecture from the ground up:**

* **🧠 BrainDB & Knowledge Distillation:** Distill intelligence from massive frontier models (Claude, DeepSeek, GPT) into a local SQLite knowledge base (`taligent_brain.db`). Your local 14B–27B model automatically retrieves proven **Playbooks**, **Negative Constraints**, and **Error Solutions**—making small local models perform like 400B+ giants.
* **🧬 Real-Time Self-Evolution (`create_skill`):** Missing a tool? TaliGent writes a new Python skill on the fly, validates its syntax safely via `ast.parse`, and hot-reloads it into memory with **zero downtime or restarts**.
* **👁️ Hybrid Control (Zero-Mouse UIA + SafiGrid Vision):** Interacts directly with Windows UI Automation trees (`invoke_element`) for instant, token-free precision—and seamlessly switches to **SafiGrid** visual grounding when needed. Need pure coding speed? Toggle `--no-vision` to save tokens.
* **🛡️ Hardware-Aware Watchers & Loop Guards:** Built-in subagents actively monitor long-running GPU tasks (like ComfyUI video pipelines) to prevent VRAM bottlenecks, while the **Duplicate Action Guard** stops infinite error loops before they start.
* **🎯 Live Mid-Flight Steering (`/steer`):** Never waste time restarting a long task. Inject real-time course corrections while the agent is actively thinking and executing.
* **📱 Remote WhatsApp & Local Voice Cloning (`XTTS-v2`):** Message or send voice notes to your PC via WhatsApp. TaliGent transcribes locally via Whisper, executes complex desktop workflows, and replies in a custom-cloned local voice—100% offline and private.

---

## ⚡ Real-World Showcase: Autonomous Multi-Scene Video Pipeline

In a single prompt, TaliGent autonomously:
1. Reads a 2-minute multi-shot storyboard script.
2. Drives **ComfyUI** locally on a single RTX 4060 Ti (16GB), actively monitoring VRAM usage.
3. Extracts the exact final frame of each generated clip to seed the next scene—achieving a seamless, continuous **"One-Shot"** camera motion across multiple segments.
4. Inspects outputs visually (`inspect_image`) to self-correct anomalies and stitches the final production together.

---

## 🚀 Quick Start (CLI & Interactive Mode)

### 1. Interactive Glassmorphism UI / CLI
Launch TaliGent in full interactive mode with live context compaction and real-time steering:
```bash
python main.py
```

### 2. Autonomous Headless Execution
Run complex tasks directly from your terminal with custom token/vision controls:
```bash
# Pure coding/terminal task with vision disabled for maximum speed
python main.py --task "Refactor the data pipeline and run unit tests" --no-vision

# Strict step budget for automated workflows
python main.py --task "Generate daily report and send via WhatsApp" --max-steps 25
```

### 3. Live Commands Inside a Session
* `/steer <instruction>` — Redirect the agent mid-execution without losing context.
* `/compact` — Compress conversation history intelligently to keep inference fast.
* `/skills` — View all built-in and self-created hot-reloaded tools.

---

## 🗺️ Open-Core Editions

* **TaliGent Core (Free & Open Source):** Full Electron Aero Glassmorphism UI, Animated Mascot & Personality Souls, Autonomous Plan-Then-Execute Agent Loop, `/steer` Live Steering, Context Compaction, Self-Evolution (`create_skill`), Hybrid UIA + SafiGrid Vision, Long-Task Watchers, WhatsApp Bridge (Text, Files, PC Tools + Fast Neural `Edge-TTS`), Standalone `Voice Studio` (`Edge-TTS` + MCP), Self-Learning `BrainDB` Engine, and all Local/Cloud AI Providers.
* **TaliGent Pro (Modular Extensions):** Local `XTTS-v2` Neural Voice Cloning, `ElevenLabs HD` Cloud Voice Integration, and Pre-distilled `BrainDB` Domain Knowledge & Composite Skill Packs.

---

## 🤝 Connect & Follow the Journey

Built by **Safi** — engineered for developers, creators, and local AI enthusiasts who demand true autonomy from their hardware.

* ⭐ **Star this repo** to follow updates and upcoming Pro releases!
