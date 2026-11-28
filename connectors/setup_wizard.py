#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Setup Wizard
معالج إعداد الاتصال للمنصات المختلفة

يوفر واجهة تفاعلية للمستخدم لإعداد:
- WhatsApp (Bot Mode أو Self-Chat)
- Telegram Bot Token
- أرقام الهواتف المسموحة
- إعادة الضبط التلقائي في أي وقت
"""

import json
from pathlib import Path
from typing import Any, Dict, List, Optional
import logging

logger = logging.getLogger(__name__)


class SetupWizard:
    """معالج إعداد تفاعلي للاتصالات"""
    
    def __init__(self, config_path: str = None):
        self.config_path = Path(config_path) if config_path else Path("data/connectors_config.json")
        self.config: Dict[str, Any] = {}
        self._load_config()
    
    def _load_config(self):
        """تحميل الإعدادات الحالية"""
        try:
            if self.config_path.exists():
                with open(self.config_path, 'r', encoding='utf-8') as f:
                    self.config = json.load(f)
        except Exception as e:
            logger.error(f"Error loading config: {e}")
            self._create_default_config()
    
    def _save_config(self):
        """حفظ الإعدادات"""
        try:
            self.config_path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.config_path, 'w', encoding='utf-8') as f:
                json.dump(self.config, f, indent=2, ensure_ascii=False)
            logger.info("💾 Configuration saved")
        except Exception as e:
            logger.error(f"Error saving config: {e}")
    
    def _create_default_config(self):
        """إنشاء إعدادات افتراضية"""
        self.config = {
            "whatsapp": {
                "enabled": False,
                "mode": "bot",
                "allowed_users": [],
                "webhook_port": 8080,
                "session_timeout": 3600
            },
            "telegram": {
                "enabled": False,
                "bot_token": "",
                "allowed_chats": [],
                "polling_interval": 1.0
            }
        }
    
    def setup_whatsapp(self):
        """إعداد WhatsApp Connector"""
        print("\n" + "="*60)
        print("📱 WhatsApp Setup Wizard")
        print("="*60)
        
        if "whatsapp" not in self.config:
            self.config["whatsapp"] = {}
        
        # Enable/Disable
        while True:
            choice = input("\n1. هل تريد تفعيل WhatsApp؟ (y/n): ").strip().lower()
            if choice in ['y', 'yes', 'ن']:
                self.config["whatsapp"]["enabled"] = True
                break
            elif choice in ['n', 'no', 'لا']:
                self.config["whatsapp"]["enabled"] = False
                print("❌ WhatsApp غير مفعل")
                return
            else:
                print("⚠️ إدخال غير صحيح، حاول مرة أخرى")
        
        # Mode selection
        while True:
            print("\n2. اختر وضع التشغيل:")
            print("   [1] Bot Mode (WhatsApp Cloud API) - للرد التلقائي")
            print("   [2] Self-Chat Mode (Baileys) - للمحادثة مع نفسك")
            choice = input("اختر الرقم (1/2): ").strip()
            if choice == '1':
                self.config["whatsapp"]["mode"] = "bot"
                break
            elif choice == '2':
                self.config["whatsapp"]["mode"] = "self-chat"
                break
            else:
                print("⚠️ إدخال غير صحيح")
        
        # Allowed users (for bot mode)
        if self.config["whatsapp"]["mode"] == "bot":
            print("\n3. أرقام الهواتف المسموحة (فصل بينها بفاصلة):")
            print("   مثال: +201234567890,+966501234567")
            users_input = input("أدخل الأرقام (أو اترك فارغ للسماح للجميع): ").strip()
            if users_input:
                users = [u.strip() for u in users_input.split(',')]
                self.config["whatsapp"]["allowed_users"] = users
                print(f"✅ تم إضافة {len(users)} رقم")
            else:
                self.config["whatsapp"]["allowed_users"] = []
                print("⚠️ السماح للجميع (غير موصى به للأمان)")
        
        # Webhook port
        try:
            port_input = input("\n4. منفذ Webhook (افتراضي 8080): ").strip()
            if port_input:
                self.config["whatsapp"]["webhook_port"] = int(port_input)
        except ValueError:
            self.config["whatsapp"]["webhook_port"] = 8080
        
        print("\n✅ تم إعداد WhatsApp بنجاح!")
        self._save_config()
    
    def setup_telegram(self):
        """إعداد Telegram Connector"""
        print("\n" + "="*60)
        print("✈️ Telegram Setup Wizard")
        print("="*60)
        
        if "telegram" not in self.config:
            self.config["telegram"] = {}
        
        # Enable/Disable
        while True:
            choice = input("\n1. هل تريد تفعيل Telegram؟ (y/n): ").strip().lower()
            if choice in ['y', 'yes', 'ن']:
                self.config["telegram"]["enabled"] = True
                break
            elif choice in ['n', 'no', 'لا']:
                self.config["telegram"]["enabled"] = False
                print("❌ Telegram غير مفعل")
                return
            else:
                print("⚠️ إدخال غير صحيح، حاول مرة أخرى")
        
        # Bot Token
        print("\n2. أدخل Bot Token من @BotFather:")
        print("   مثال: 1234567890:ABCdefGHIjklMNOpqrsTUVwxyz")
        token = input("Bot Token: ").strip()
        if token:
            self.config["telegram"]["bot_token"] = token
            print(f"✅ تم حفظ الـ Token")
        else:
            print("⚠️ لم يتم إدخال Token - سيتم تعطيل Telegram")
            self.config["telegram"]["enabled"] = False
            return
        
        # Allowed chats
        print("\n3. معرفات المحادثات المسموحة (فصل بينها بفاصلة):")
        print("   مثال: 123456789,-987654321")
        print("   اترك فارغ للسماح للجميع")
        chats_input = input("أدخل معرفات المحادثات: ").strip()
        if chats_input:
            chats = [c.strip() for c in chats_input.split(',')]
            self.config["telegram"]["allowed_chats"] = chats
            print(f"✅ تم إضافة {len(chats)} محادثة")
        else:
            self.config["telegram"]["allowed_chats"] = []
            print("⚠️ السماح للجميع (غير موصى به للأمان)")
        
        # Polling interval
        try:
            interval_input = input("\n4. فترة الـ Polling بالثواني (افتراضي 1): ").strip()
            if interval_input:
                self.config["telegram"]["polling_interval"] = float(interval_input)
        except ValueError:
            self.config["telegram"]["polling_interval"] = 1.0
        
        print("\n✅ تم إعداد Telegram بنجاح!")
        self._save_config()
    
    def reset_platform(self, platform: str):
        """إعادة ضبط إعدادات منصة معينة"""
        if platform == "whatsapp":
            self.config["whatsapp"] = {
                "enabled": False,
                "mode": "bot",
                "allowed_users": [],
                "webhook_port": 8080,
                "session_timeout": 3600
            }
        elif platform == "telegram":
            self.config["telegram"] = {
                "enabled": False,
                "bot_token": "",
                "allowed_chats": [],
                "polling_interval": 1.0
            }
        
        self._save_config()
        print(f"🔄 تم إعادة ضبط إعدادات {platform}")
    
    def show_current_config(self):
        """عرض الإعدادات الحالية"""
        print("\n" + "="*60)
        print("📋 Current Configuration")
        print("="*60)
        
        if not self.config:
            print("⚠️ لا توجد إعدادات محفوظة")
            return
        
        # WhatsApp config
        wa = self.config.get("whatsapp", {})
        print(f"\n📱 WhatsApp:")
        print(f"   Status: {'✅ Enabled' if wa.get('enabled') else '❌ Disabled'}")
        print(f"   Mode: {wa.get('mode', 'bot')}")
        print(f"   Allowed Users: {len(wa.get('allowed_users', []))} users")
        
        # Telegram config
        tg = self.config.get("telegram", {})
        print(f"\n✈️ Telegram:")
        print(f"   Status: {'✅ Enabled' if tg.get('enabled') else '❌ Disabled'}")
        token_display = "***" + tg.get('bot_token', '')[-4:] if tg.get('bot_token') else "Not set"
        print(f"   Bot Token: {token_display}")
        print(f"   Allowed Chats: {len(tg.get('allowed_chats', []))} chats")
    
    def run_interactive_menu(self):
        """قائمة تفاعلية للإعداد"""
        while True:
            print("\n" + "="*60)
            print("🔧 Connectors Setup Menu")
            print("="*60)
            print("[1] Setup WhatsApp")
            print("[2] Setup Telegram")
            print("[3] Show Current Configuration")
            print("[4] Reset WhatsApp Settings")
            print("[5] Reset Telegram Settings")
            print("[6] Export Configuration to File")
            print("[7] Import Configuration from File")
            print("[0] Exit")
            
            choice = input("\nاختر العملية: ").strip()
            
            if choice == '1':
                self.setup_whatsapp()
            elif choice == '2':
                self.setup_telegram()
            elif choice == '3':
                self.show_current_config()
            elif choice == '4':
                self.reset_platform("whatsapp")
            elif choice == '5':
                self.reset_platform("telegram")
            elif choice == '6':
                self._export_to_file()
            elif choice == '7':
                self._import_from_file()
            elif choice == '0':
                print("\n👋 Goodbye!")
                break
            else:
                print("⚠️ خيار غير صحيح")
    
    def _export_to_file(self):
        """تصدير الإعدادات إلى ملف JSON"""
        export_path = Path("data/connectors_config_backup.json")
        try:
            with open(export_path, 'w', encoding='utf-8') as f:
                json.dump(self.config, f, indent=2, ensure_ascii=False)
            print(f"💾 تم التصدير إلى: {export_path}")
        except Exception as e:
            print(f"❌ خطأ في التصدير: {e}")
    
    def _import_from_file(self):
        """استيراد الإعدادات من ملف JSON"""
        import_path = Path(input("أدخل مسار الملف: ").strip())
        try:
            with open(import_path, 'r', encoding='utf-8') as f:
                imported_config = json.load(f)
            self.config.update(imported_config)
            self._save_config()
            print("✅ تم الاستيراد بنجاح")
        except Exception as e:
            print(f"❌ خطأ في الاستيراد: {e}")


if __name__ == "__main__":
    wizard = SetupWizard()
    wizard.run_interactive_menu()