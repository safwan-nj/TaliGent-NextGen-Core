#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
WhatsApp Common Utilities
الوظائف المشتركة لـ WhatsApp Connector

مستوحى من Hermes Agent:
- AccessPolicyMixin: سياسات الوصول (allow-list, DM gating)
- Mention detection: اكتشاف الـ mentions في الرسائل
- Message filtering: تصفية الرسائل
"""

import re
from typing import Any, Dict, List, Optional
import logging

logger = logging.getLogger(__name__)


class AccessPolicyMixin:
    """مixin لسياسات الوصول والتحكم في الرسائل"""
    
    def __init__(self, allowed_users: List[str] = None, dm_gating_enabled: bool = True):
        self.allowed_users = allowed_users or []
        self.dm_gating_enabled = dm_gating_enabled
    
    def is_allowed_user(self, user_id: str) -> bool:
        """
        التحقق مما إذا كان المستخدم مسموحاً له بالإرسال
        
        القواعد:
        1. إذا كانت allow-list فارغة → السماح للجميع
        2. إذا كانت موجودة → السماح فقط للأعضاء فيها
        """
        if not self.allowed_users:
            return True  # No restrictions
        return user_id in self.allowed_users
    
    def should_process_message(self, message_data: Dict[str, Any]) -> bool:
        """
        تحديد ما إذا كان يجب معالجة الرسالة
        
        الفحوصات:
        1. هل المستخدم مسموح له؟
        2. هل DM gating مفعل والمستخدم غير في القائمة؟
        3. هل الرسالة mention للـ bot؟
        """
        user_id = message_data.get('sender_id') or message_data.get('from')
        
        # Check allow-list
        if not self.is_allowed_user(user_id):
            logger.debug(f"User {user_id} not in allowed list")
            return False
        
        # Check DM gating
        if self.dm_gating_enabled and self.allowed_users:
            if user_id not in self.allowed_users:
                return False
        
        return True
    
    def detect_mention(self, content: str, bot_username: str = None) -> bool:
        """
        اكتشاف ما إذا كانت الرسالة تحتوي على mention للـ bot
        
        الصيغ المدعومة:
        - @botname
        - @botname@
        - \u206c@botname (zero-width space)
        """
        if not content:
            return False
            
        # Remove zero-width characters for cleaner matching
        clean_content = re.sub(r'[\u200b\u200c\u200d]', '', content)
        
        # Check for @ mentions
        mention_pattern = r'@\w+'
        mentions = re.findall(mention_pattern, clean_content)
        
        if not bot_username:
            return len(mentions) > 0
            
        return any(bot_username.lower() in m.lower() for m in mentions)
    
    def extract_mentioned_users(self, content: str) -> List[str]:
        """
        استخراج جميع الـ mentions من الرسالة
        """
        mention_pattern = r'@([\w]+)'
        return re.findall(mention_pattern, content)


def filter_message_content(content: str, max_length: int = 4096) -> str:
    """
    تصفية وتقليم محتوى الرسالة
    
    - إزالة الأحرف غير الصالحة
    - قص المحتوى إذا تجاوز الحد الأقصى
    """
    if not content:
        return content
    
    # Remove control characters except newlines and tabs
    filtered = ''.join(
        char for char in content 
        if ord(char) > 31 or char in '\n\r\t'
    )
    
    # Trim to max length
    if len(filtered) > max_length:
        filtered = filtered[:max_length-3] + '...'
    
    return filtered


def parse_whatsapp_message(message_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    تحليل بيانات الرسالة من WhatsApp وتوحيد الصيغة
    
    إرجاع:
    {
        'sender_id': str,
        'content': str,
        'timestamp': datetime,
        'is_group': bool,
        'group_id': str or None,
        'message_type': str (text, image, video, etc.)
    }
    """
    result = {}
    
    # Extract sender ID
    if 'from' in message_data:
        result['sender_id'] = message_data['from']
    elif 'sender_id' in message_data:
        result['sender_id'] = message_data['sender_id']
    else:
        result['sender_id'] = str(message_data.get('sender', ''))
    
    # Extract content
    if 'body' in message_data:
        result['content'] = message_data['body']
    elif 'message' in message_data:
        msg = message_data['message']
        if isinstance(msg, dict):
            result['content'] = msg.get('conversation', '') or msg.get('extendedTextMessage', {}).get('text', '')
        else:
            result['content'] = str(msg)
    else:
        result['content'] = str(message_data.get('content', ''))
    
    # Extract timestamp
    if 'timestamp' in message_data:
        result['timestamp'] = message_data['timestamp']
    else:
        from datetime import datetime
        result['timestamp'] = datetime.now().isoformat()
    
    # Check if group message
    server_part = result['sender_id'].split('@')[-1] if '@' in result['sender_id'] else ''
    result['is_group'] = server_part == 'g.us'
    
    if result['is_group']:
        result['group_id'] = message_data.get('groupId', '')
    else:
        result['group_id'] = None
    
    # Determine message type
    if 'extendedTextMessage' in message_data or 'conversation' in message_data:
        result['message_type'] = 'text'
    elif 'imageMessage' in message_data:
        result['message_type'] = 'image'
    elif 'videoMessage' in message_data:
        result['message_type'] = 'video'
    elif 'audioMessage' in message_data:
        result['message_type'] = 'audio'
    else:
        result['message_type'] = 'unknown'
    
    return result
