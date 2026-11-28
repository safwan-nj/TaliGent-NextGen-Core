#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TaliGent Connectors System
نظام الربط بمنصات التواصل الاجتماعي

معمارية مستوحاة من Hermes Agent مع تحسينات:
- إعادة ضبط كاملة في أي وقت
- تخزين الجلسات واستعادتها تلقائياً
- واجهة موحدة لجميع المنصات
"""

from .base_connector import BaseConnector
from .config_manager import ConfigManager
from .session_storage import SessionStorage

__version__ = "1.0.0"
__all__ = [
    'BaseConnector',
    'ConfigManager', 
    'SessionStorage'
]
