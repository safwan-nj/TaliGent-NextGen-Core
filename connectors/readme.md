# Messaging Connectors

Unified connector layer linking external messaging channels with TaliGent's `CoreEngine` and `BusManager`.

## Structure

- `base_connector.py` — Abstract base class defining lifecycle and message hooks (`connect`, `disconnect`, `send_message`).
- `config_manager.py` — Reads and updates per-platform configuration in `data/connectors_config.json`.
- `session_storage.py` — Local session state persistence.
- `whatsapp/` — WhatsApp Web integration powered by `@whiskeysockets/baileys` (`bridge/bridge.mjs`) and `whatsapp_manager.py` (QR pairing, allowed-number filtering, activation keywords, file/image/screenshot transfer, incoming audio transcription, and `Edge-TTS` voice replies).
- `telegram/` — Telegram Bot API connector (`telegram_connector.py`).
