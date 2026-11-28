#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Session Storage & Recovery System
نظام تخزين واستعادة الجلسات

يوفر:
- حفظ حالة الجلسات في SQLite
- استعادة تلقائية عند إعادة التشغيل
- أرشفة الجلسات القديمة
- إدارة دورة حياة الجلسة كاملة
"""

import sqlite3
import json
import hashlib
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional
import logging

logger = logging.getLogger(__name__)


class SessionStorage:
    """نظام تخزين واستعادة الجلسات"""
    
    def __init__(self, db_path: str = None):
        self.db_path = Path(db_path) if db_path else Path("data/connectors_sessions.db")
        self._ensure_db()
    
    def _ensure_db(self):
        """إنشاء قاعدة البيانات والجداول"""
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(self.db_path))
        cursor = conn.cursor()
        
        # جدول الجلسات
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT UNIQUE NOT NULL,
                platform TEXT NOT NULL,
                user_id TEXT NOT NULL,
                status TEXT DEFAULT 'active',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                last_activity TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                metadata TEXT
            )
        """)
        
        # جدول سجل الأحداث
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS session_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL,
                event_type TEXT NOT NULL,
                event_data TEXT,
                timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (session_id) REFERENCES sessions(id)
            )
        """)
        
        conn.commit()
        conn.close()
    
    def _get_connection(self):
        """الحصول على اتصال بقاعدة البيانات"""
        return sqlite3.connect(str(self.db_path))
    
    def create_session(self, session_id: str, platform: str, user_id: str, metadata: Dict = None) -> bool:
        """إنشاء جلسة جديدة"""
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            
            metadata_json = json.dumps(metadata or {}, ensure_ascii=False)
            
            cursor.execute("""
                INSERT OR REPLACE INTO sessions (session_id, platform, user_id, status, metadata)
                VALUES (?, ?, ?, 'active', ?)
            """, (session_id, platform, user_id, metadata_json))
            
            conn.commit()
            conn.close()
            logger.info(f"✅ Created session: {session_id} for {platform}")
            return True
        except Exception as e:
            logger.error(f"Error creating session: {e}")
            return False
    
    def get_session(self, session_id: str) -> Optional[Dict]:
        """الحصول على جلسة معينة"""
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM sessions WHERE session_id = ?", (session_id,))
            row = cursor.fetchone()
            conn.close()
            
            if row:
                columns = ['id', 'session_id', 'platform', 'user_id', 'status', 
                          'created_at', 'updated_at', 'last_activity', 'metadata']
                session_data = dict(zip(columns, row))
                session_data['metadata'] = json.loads(row[8]) if row[8] else {}
                return session_data
            return None
        except Exception as e:
            logger.error(f"Error getting session: {e}")
            return None
    
    def get_active_sessions(self, platform: str = None) -> List[Dict]:
        """الحصول على جميع الجلسات النشطة"""
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            
            if platform:
                cursor.execute("SELECT * FROM sessions WHERE status = 'active' AND platform = ?", (platform,))
            else:
                cursor.execute("SELECT * FROM sessions WHERE status = 'active'")
            
            rows = cursor.fetchall()
            conn.close()
            
            sessions = []
            for row in rows:
                columns = ['id', 'session_id', 'platform', 'user_id', 'status',
                          'created_at', 'updated_at', 'last_activity', 'metadata']
                session_data = dict(zip(columns, row))
                session_data['metadata'] = json.loads(row[8]) if row[8] else {}
                sessions.append(session_data)
            
            return sessions
        except Exception as e:
            logger.error(f"Error getting active sessions: {e}")
            return []
    
    def update_session_activity(self, session_id: str):
        """تحديث وقت النشاط الأخير للجلسة"""
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            cursor.execute("""
                UPDATE sessions SET last_activity = CURRENT_TIMESTAMP, updated_at = CURRENT_TIMESTAMP
                WHERE session_id = ?
            """, (session_id,))
            conn.commit()
            conn.close()
        except Exception as e:
            logger.error(f"Error updating session activity: {e}")
    
    def update_session_metadata(self, session_id: str, metadata: Dict):
        """تحديث بيانات الجلسة"""
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            metadata_json = json.dumps(metadata, ensure_ascii=False)
            cursor.execute("""
                UPDATE sessions SET metadata = ?, updated_at = CURRENT_TIMESTAMP
                WHERE session_id = ?
            """, (metadata_json, session_id))
            conn.commit()
            conn.close()
        except Exception as e:
            logger.error(f"Error updating metadata: {e}")
    
    def archive_session(self, session_id: str):
        """أرشفة جلسة (إيقافها دون حذف)"""
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            cursor.execute("""
                UPDATE sessions SET status = 'archived', updated_at = CURRENT_TIMESTAMP
                WHERE session_id = ?
            """, (session_id,))
            
            # تسجيل الحدث
            cursor.execute("""
                INSERT INTO session_events (session_id, event_type, event_data)
                VALUES (?, ?, ?)
            """, (session_id, 'archived', json.dumps({})))
            
            conn.commit()
            conn.close()
            logger.info(f"📦 Archived session: {session_id}")
        except Exception as e:
            logger.error(f"Error archiving session: {e}")
    
    def delete_session(self, session_id: str):
        """حذف جلسة بالكامل"""
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            cursor.execute("DELETE FROM sessions WHERE session_id = ?", (session_id,))
            cursor.execute("DELETE FROM session_events WHERE session_id = ?", (session_id,))
            conn.commit()
            conn.close()
            logger.info(f"🗑️ Deleted session: {session_id}")
        except Exception as e:
            logger.error(f"Error deleting session: {e}")
    
    def restore_session(self, session_id: str) -> Optional[Dict]:
        """استعادة جلسة من الأرشفة"""
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            cursor.execute("""
                UPDATE sessions SET status = 'active', updated_at = CURRENT_TIMESTAMP
                WHERE session_id = ?
            """, (session_id,))
            
            # تسجيل الحدث
            cursor.execute("""
                INSERT INTO session_events (session_id, event_type, event_data)
                VALUES (?, ?, ?)
            """, (session_id, 'restored', json.dumps({})))
            
            conn.commit()
            
            # إرجاع بيانات الجلسة
            cursor.execute("SELECT * FROM sessions WHERE session_id = ?", (session_id,))
            row = cursor.fetchone()
            conn.close()
            
            if row:
                columns = ['id', 'session_id', 'platform', 'user_id', 'status',
                          'created_at', 'updated_at', 'last_activity', 'metadata']
                session_data = dict(zip(columns, row))
                session_data['metadata'] = json.loads(row[8]) if row[8] else {}
                logger.info(f"♻️ Restored session: {session_id}")
                return session_data
            return None
        except Exception as e:
            logger.error(f"Error restoring session: {e}")
            return None
    
    def cleanup_expired_sessions(self, max_age_hours: int = 24):
        """تنظيف الجلسات المنتهية الصلاحية"""
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            
            cutoff_time = datetime.now() - timedelta(hours=max_age_hours)
            
            # أرشفة الجلسات غير النشطة
            cursor.execute("""
                UPDATE sessions SET status = 'archived'
                WHERE status = 'active' AND last_activity < ?
            """, (cutoff_time.isoformat(),))
            
            conn.commit()
            conn.close()
            logger.info(f"🧹 Cleaned up expired sessions")
        except Exception as e:
            logger.error(f"Error cleaning sessions: {e}")
    
    def log_session_event(self, session_id: str, event_type: str, data: Dict = None):
        """تسجيل حدث في سجل الجلسة"""
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            event_data = json.dumps(data or {}, ensure_ascii=False)
            cursor.execute("""
                INSERT INTO session_events (session_id, event_type, event_data)
                VALUES (?, ?, ?)
            """, (session_id, event_type, event_data))
            conn.commit()
            conn.close()
        except Exception as e:
            logger.error(f"Error logging event: {e}")
