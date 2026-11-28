#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Config Manager
إدارة إعدادات الاتصال للمنصات المختلفة

يوفر:
- قراءة/كتابة الإعدادات من ملف JSON
- دعم إعادة الضبط التلقائي في أي وقت
- تخزين مفاتيح API وأرقام الهواتف المسموحة
"""

import json
import os
from pathlib import Path
from typing import Any, Dict, Optional
import logging

logger = logging.getLogger(__name__)


class ConfigManager:
    """مدير الإعدادات لجميع منصات التواصل"""
    
    def __init__(self, config_path: str = None):
        self.config_path = Path(config_path) if config_path else Path("data/connectors_config.json")
        self.config: Dict[str, Any] = {}
        self._load()
    
    def _load(self):
        """تحميل الإعدادات من الملف"""
        try:
            if self.config_path.exists():
                with open(self.config_path, 'r', encoding='utf-8') as f:
                    self.config = json.load(f)
                logger.info("✅ Loaded connectors config")
            else:
                self._create_default_config()
        except Exception as e:
            logger.error(f"Error loading config: {e}")
            self._create_default_config()
    
    def _create_default_config(self):
        """إنشاء إعدادات افتراضية"""
        self.config = {
            "whatsapp": {
                "enabled": False,
                "mode": "self-chat",  # 'bot' or 'self-chat'
                "allowed_users": [],
                "forward_to_engine": False,
                "allow_pc_control": True,
                "auto_connect": True,
                "session_timeout": 3600
            },
            "telegram": {
                "enabled": False,
                "bot_token": "",
                "allowed_chats": [],
                "polling_interval": 1.0
            }
        }
        self._save()
    
    def _save(self):
        """حفظ الإعدادات في الملف"""
        try:
            self.config_path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.config_path, 'w', encoding='utf-8') as f:
                json.dump(self.config, f, indent=2, ensure_ascii=False)
            logger.info("💾 Saved connectors config")
        except Exception as e:
            logger.error(f"Error saving config: {e}")
    
    def get_platform_config(self, platform: str) -> Dict[str, Any]:
        """الحصول على إعدادات منصة معينة"""
        return self.config.get(platform, {})
    
    def set_platform_config(self, platform: str, key: str, value: Any):
        """تعديل إعداد معين لمنصة"""
        if platform not in self.config:
            self.config[platform] = {}
        self.config[platform][key] = value
        self._save()
    
    def update_platform_config(self, platform: str, updates: Dict[str, Any]):
        """تحديث عدة إعدادات دفعة واحدة"""
        if platform not in self.config:
            self.config[platform] = {}
        self.config[platform].update(updates)
        self._save()
    
    def reset_platform_config(self, platform: str):
        """إعادة ضبط إعدادات منصة بالكامل"""
        if platform == "whatsapp":
            self.config[platform] = {
                "enabled": False,
                "mode": "self-chat",
                "allowed_users": [],
                "forward_to_engine": False,
                "allow_pc_control": True,
                "auto_connect": True,
                "session_timeout": 3600
            }
        elif platform == "telegram":
            self.config[platform] = {
                "enabled": False,
                "bot_token": "",
                "allowed_chats": [],
                "polling_interval": 1.0
            }
        self._save()
        logger.info(f"🔄 Reset config for {platform}")
    
    def add_allowed_user(self, platform: str, user_id: str):
        """إضافة مستخدم للمسموحين"""
        if platform == "whatsapp":
            if "allowed_users" not in self.config[platform]:
                self.config[platform]["allowed_users"] = []
            if user_id not in self.config[platform]["allowed_users"]:
                self.config[platform]["allowed_users"].append(user_id)
        elif platform == "telegram":
            if "allowed_chats" not in self.config[platform]:
                self.config[platform]["allowed_chats"] = []
            if user_id not in self.config[platform]["allowed_chats"]:
                self.config[platform]["allowed_chats"].append(user_id)
        self._save()
    
    def remove_allowed_user(self, platform: str, user_id: str):
        """إزالة مستخدم من المسموحين"""
        key = "allowed_users" if platform == "whatsapp" else "allowed_chats"
        if key in self.config.get(platform, {}):
            self.config[platform][key] = [u for u in self.config[platform][key] if u != user_id]
            self._save()
    
    def get_all_config(self) -> Dict[str, Any]:
        """الحصول على كل الإعدادات"""
        return self.config
    
    def export_config(self) -> str:
        """تصدير الإعدادات كـ JSON string"""
        return json.dumps(self.config, indent=2, ensure_ascii=False)
    
    def import_config(self, config_str: str):
        """استيراد إعدادات من JSON string"""
        try:
            imported = json.loads(config_str)
            self.config.update(imported)
            self._save()
            return True
        except Exception as e:
            logger.error(f"Import error: {e}")
            return False