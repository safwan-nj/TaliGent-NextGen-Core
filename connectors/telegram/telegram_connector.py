#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Telegram Connector
الربط مع Telegram عبر Bot API

الميزات:
- اتصال عبر Telegram Bot API
- Polling للرسائل الواردة
- إرسال الرسائل والوسائط
- إدارة الجلسات
"""

import asyncio
import logging
import httpx
from typing import Any, Callable, Dict, Optional
from datetime import datetime

logger = logging.getLogger(__name__)


class TelegramConnector:
    """معالج الربط مع Telegram"""
    
    BASE_URL = "https://api.telegram.org/bot"
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.bot_token = config.get("bot_token", "")
        self.enabled = config.get("enabled", False)
        self.allowed_chats = config.get("allowed_chats", [])
        self.polling_interval = config.get("polling_interval", 1.0)
        
        # State
        self.is_connected = False
        self.last_update_id: Optional[int] = None
        self.on_message_callback: Optional[Callable] = None
        self.on_status_change: Optional[Callable] = None
        self._running = False
        
    async def connect(self) -> bool:
        """إنشاء اتصال مع Telegram Bot API"""
        if not self.enabled or not self.bot_token:
            logger.warning("Telegram connector is disabled or no token provided")
            return False
            
        logger.info("Connecting to Telegram Bot API...")
        
        try:
            # Verify bot token by getting bot info
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.get(f"{self.BASE_URL}{self.bot_token}/getMe")
                data = response.json()
                
                if data.get("ok"):
                    self.is_connected = True
                    self.bot_username = data["result"].get("username", "")
                    logger.info(f"✅ Connected to Telegram as @{self.bot_username}")
                    self._notify_status_change(True)
                    return True
                else:
                    logger.error("Invalid bot token")
                    return False
                    
        except Exception as e:
            logger.error(f"Failed to connect to Telegram: {e}")
            self.is_connected = False
            return False
    
    async def disconnect(self):
        """قطع الاتصال مع Telegram"""
        logger.info("Disconnecting from Telegram...")
        self._running = False
        self.is_connected = False
        self._notify_status_change(False)
        logger.info("❌ Disconnected from Telegram")
    
    async def send_message(self, chat_id: str, content: str, parse_mode: str = "Markdown") -> bool:
        """إرسال رسالة إلى محادثة معينة"""
        if not self.is_connected or not self.bot_token:
            logger.error("Not connected to Telegram")
            return False
            
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.post(
                    f"{self.BASE_URL}{self.bot_token}/sendMessage",
                    json={
                        "chat_id": chat_id,
                        "text": content,
                        "parse_mode": parse_mode
                    }
                )
                data = response.json()
                return data.get("ok", False)
        except Exception as e:
            logger.error(f"Error sending message: {e}")
            return False
    
    async def listen_for_messages(self):
        """الاستماع للرسائل الواردة عبر Long Polling"""
        if not self.is_connected:
            return
            
        logger.info("Starting to listen for Telegram messages...")
        self._running = True
        
        while self._running and self.is_connected:
            try:
                updates = await self._poll_updates()
                
                for update in updates:
                    await self._handle_update(update)
                    
            except Exception as e:
                logger.error(f"Error in message listener: {e}")
                await asyncio.sleep(1)
    
    async def _poll_updates(self) -> list:
        """Polling للرسائل الجديدة"""
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                params = {
                    "timeout": 20,  # Long polling timeout
                    "allowed_updates": ["message", "edited_message"]
                }
                
                if self.last_update_id:
                    params["offset"] = self.last_update_id + 1
                
                response = await client.get(
                    f"{self.BASE_URL}{self.bot_token}/getUpdates",
                    params=params
                )
                data = response.json()
                
                if data.get("ok"):
                    updates = data.get("result", [])
                    # Update last_update_id
                    for update in updates:
                        self.last_update_id = update.get("update_id")
                    return updates
                return []
        except Exception as e:
            logger.error(f"Error polling updates: {e}")
            return []
    
    async def _handle_update(self, update: Dict[str, Any]):
        """معالجة تحديث واحد (رسالة واردة)"""
        message = update.get("message", {})
        if not message:
            return
            
        chat_id = str(message.get("chat", {}).get("id", ""))
        content = message.get("text", "")
        
        # Check if chat is allowed
        if self.allowed_chats and chat_id not in self.allowed_chats:
            return
        
        # Call callback
        if self.on_message_callback:
            try:
                await self.on_message_callback({
                    "platform": "telegram",
                    "chat_id": chat_id,
                    "content": content,
                    "message_type": message.get("type", "text"),
                    "timestamp": datetime.fromtimestamp(message.get("date", 0))
                })
            except Exception as e:
                logger.error(f"Error in message callback: {e}")
    
    def set_message_callback(self, callback: Callable):
        """تعيين دالة معالجة الرسائل الواردة"""
        self.on_message_callback = callback
    
    def _notify_status_change(self, is_connected: bool):
        """إخطار بتغيير حالة الاتصال"""
        if self.on_status_change:
            try:
                self.on_status_change({
                    "platform": "telegram",
                    "is_connected": is_connected,
                    "timestamp": datetime.now().isoformat()
                })
            except Exception as e:
                logger.error(f"Error in status callback: {e}")
    
    def get_status(self) -> Dict[str, Any]:
        """الحصول على حالة الاتصال"""
        return {
            "platform": "telegram",
            "is_connected": self.is_connected,
            "enabled": self.enabled,
            "bot_username": getattr(self, "bot_username", None)
        }
