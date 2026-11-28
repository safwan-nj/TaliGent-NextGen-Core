#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Base Connector Class
الواجهة الموحدة لجميع منصات التواصل

مستوحاة من Hermes Agent مع تحسينات:
- دورة حياة كاملة (إنشاء/إعادة ضبط/تدمير)
- إدارة أخطاء ذكية مع إعادة المحاولة
- دعم Webhooks و Polling
"""

import abc
import asyncio
import logging
from datetime import datetime, timedelta
from enum import Enum
from typing import Any, Callable, Dict, Optional
import json

logger = logging.getLogger(__name__)


class ConnectorState(Enum):
    """حالات الاتصال"""
    DISCONNECTED = "disconnected"
    CONNECTING = "connecting"
    CONNECTED = "connected"
    RECONNECTING = "reconnecting"
    ERROR = "error"


class BaseConnector(metaclass=abc.ABCMeta):
    """الواجهة الأساسية لجميع منصات التواصل"""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.state = ConnectorState.DISCONNECTED
        self.session_id: Optional[str] = None
        self.last_activity: Optional[datetime] = None
        self.reconnect_attempts = 0
        self.max_reconnect_attempts = 5
        
        # Callbacks
        self.on_message_callback: Optional[Callable] = None
        self.on_status_change: Optional[Callable] = None
        
    @property
    def platform_name(self) -> str:
        """اسم المنصة (يجب تعريفه في الـ subclass)"""
        raise NotImplementedError
    
    @abc.abstractmethod
    async def connect(self) -> bool:
        """إنشاء اتصال جديد بالمنصة"""
        pass
    
    @abc.abstractmethod
    async def disconnect(self):
        """قطع الاتصال"""
        pass
    
    @abc.abstractmethod
    async def send_message(self, recipient: str, content: str) -> bool:
        """إرسال رسالة"""
        pass
    
    @abc.abstractmethod
    async def listen_for_messages(self):
        """الاستماع للرسائل الواردة (Polling أو WebSocket)"""
        pass
    
    def set_message_callback(self, callback: Callable):
        """تعيين دالة معالجة الرسائل الواردة"""
        self.on_message_callback = callback
    
    def notify_status_change(self, new_state: ConnectorState):
        """إخطار بتغيير الحالة"""
        old_state = self.state
        self.state = new_state
        self.last_activity = datetime.now()
        
        if self.on_status_change:
            try:
                self.on_status_change({
                    'platform': self.platform_name,
                    'old_state': old_state.value,
                    'new_state': new_state.value,
                    'timestamp': datetime.now().isoformat()
                })
            except Exception as e:
                logger.error(f"Error in status callback: {e}")
    
    async def reset_connection(self) -> bool:
        """إعادة ضبط الاتصال بالكامل (مثل Hermes Agent)"""
        logger.info(f"Resetting connection for {self.platform_name}")
        
        # 1. قطع الاتصال الحالي
        await self.disconnect()
        
        # 2. تنظيف الحالة
        self.session_id = None
        self.reconnect_attempts = 0
        
        # 3. إعادة الاتصال
        return await self.connect()
    
    def is_connected(self) -> bool:
        """التحقق من حالة الاتصال"""
        return self.state == ConnectorState.CONNECTED
    
    def get_status(self) -> Dict[str, Any]:
        """الحصول على حالة الاتصال الكاملة"""
        return {
            'platform': self.platform_name,
            'state': self.state.value,
            'session_id': self.session_id,
            'last_activity': self.last_activity.isoformat() if self.last_activity else None,
            'reconnect_attempts': self.reconnect_attempts
        }
