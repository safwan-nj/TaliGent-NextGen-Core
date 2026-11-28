#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
WhatsApp Connector Module
مódul الربط مع WhatsApp

يوفر:
- اتصال عبر WhatsApp Cloud API أو Baileys
- استقبال وإرسال الرسائل
- إدارة الجلسات وإعادة الاتصال التلقائي
"""

from .whatsapp_connector import WhatsAppConnector
from .whatsapp_identity import normalize_phone, parse_wid
from .whatsapp_common import AccessPolicyMixin

__all__ = [
    'WhatsAppConnector',
    'normalize_phone',
    'parse_wid',
    'AccessPolicyMixin'
]