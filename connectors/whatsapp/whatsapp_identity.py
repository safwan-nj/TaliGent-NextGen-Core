#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
WhatsApp Identity Normalization
تطبيع معرفات المستخدمين وتوحيد الصيغ المختلفة

يدعم:
- تطبيع أرقام الهواتف (مع/بدون + أو 00)
- استخراج Wid من معرفات WhatsApp
- توحيد الصيغ المختلفة لنفس المستخدم
"""

import re
from typing import Optional, Tuple


def normalize_phone(phone: str) -> str:
    """
    تطبيع رقم الهاتف إلى صيغة موحدة (مع + ورقم الدولة)
    
    أمثلة:
    - "0123456789" -> "+201234567890" (للمصر)
    - "+966501234567" -> "+966501234567"
    - "00201234567890" -> "+201234567890"
    """
    phone = str(phone).strip()
    
    # إزالة المسافات والشرطات والأقواس
    phone = re.sub(r'[\s\-\(\)]', '', phone)
    
    # تحويل 00 إلى +
    if phone.startswith('00'):
        phone = '+' + phone[2:]
    
    # إضافة رقم الدولة إذا لم يكن موجود
    if phone.startswith('+'):
        return phone
    elif phone.startswith('0') and len(phone) > 10:
        # افتراضياً مصر (+20)
        return '+' + '20' + phone[1:]
    else:
        # إضافة + في البداية إذا لم يكن موجود
        return '+' + phone


def parse_wid(wid_string: str) -> Optional[Tuple[str, str]]:
    """
    استخراج Wid (User ID) و Server من معرف WhatsApp
    
    الصيغ المدعومة:
    - "1234567890@c.us"
    - "1234567890@s.whatsapp.net"
    - "1234567890@g.us" (مجموعة)
    
    إرجاع: (wid, server) أو None
    """
    if not wid_string:
        return None
        
    parts = wid_string.split('@')
    if len(parts) != 2:
        return None
        
    wid, server = parts
    return (wid.strip(), server.strip())


def format_wid(wid: str, server: str = 'c.us') -> str:
    """
    تجميع Wid و Server إلى معرف WhatsApp كامل
    """
    return f"{wid}@{server}"


def is_group_wid(server: str) -> bool:
    """
    التحقق مما إذا كان المعرف لمجموعة
    """
    return server == 'g.us'


def normalize_wid(wid_string: str) -> Optional[str]:
    """
    تطبيع معرف WhatsApp بالكامل
    
    1. استخراج Wid و Server
    2. تطبيع رقم الهاتف في Wid
    3. إعادة التجميع
    """
    parsed = parse_wid(wid_string)
    if not parsed:
        return None
        
    wid, server = parsed
    normalized_wid = normalize_phone(wid)
    
    # إزالة + من Wid عند استخدامه في معرف WhatsApp
    normalized_wid = normalized_wid.lstrip('+')
    
    return format_wid(normalized_wid, server)