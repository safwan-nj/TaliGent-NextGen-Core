#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Telegram Connector Module
مódul الربط مع Telegram

يوفر:
- اتصال عبر Telegram Bot API
- استقبال وإرسال الرسائل
- Polling للمessages الواردة
"""

from .telegram_connector import TelegramConnector

__all__ = [
    'TelegramConnector'
]