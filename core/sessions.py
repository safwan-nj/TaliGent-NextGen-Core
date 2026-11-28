import os
import json
import uuid
import datetime
import logging
from typing import List, Dict, Any, Optional

logger = logging.getLogger("SessionManager")

class SessionManager:
    """
    Manages persistent conversation threads, allowing quick search,
    instant recall, and continuation of previous chat sessions.
    """
    def __init__(self, storage_path: Optional[str] = None):
        if storage_path is None:
            from core.paths import get_data_file
            self.storage_path = str(get_data_file("data/sessions.json"))
        else:
            self.storage_path = storage_path

        os.makedirs(os.path.dirname(self.storage_path), exist_ok=True)
        self._ensure_storage()

    def _ensure_storage(self):
        # Only initialize storage if the file does not exist at all
        if not os.path.exists(self.storage_path):
            initial_sessions = self._generate_seed_sessions()
            try:
                with open(self.storage_path, "w", encoding="utf-8") as f:
                    json.dump(initial_sessions, f, ensure_ascii=False, indent=2)
            except Exception as e:
                logger.error(f"Failed to seed initial sessions: {e}")

    def _generate_seed_sessions(self) -> List[Dict[str, Any]]:
        """Return an empty list for clean, private initial user history."""
        return []

    def _detect_workspace_from_session(self, session: Dict[str, Any]) -> Optional[str]:
        """Auto-detect workspace directory from session messages or thoughts if missing."""
        import re
        for msg in session.get("messages", []):
            txt = msg.get("text", "")
            m = re.search(r'([A-Za-z]:\\[^"\'\r\n*?<>|]+?\b(?:Projects|Workspace|code)[\\/][^"\'\r\n*?<>|\\/]+)', txt, re.IGNORECASE)
            if m:
                cand = m.group(1).rstrip("\\/")
                if os.path.exists(cand) and os.path.isdir(cand):
                    return cand
            for th in msg.get("thoughts", []):
                m_th = re.search(r'([A-Za-z]:\\[^"\'\r\n*?<>|]+?\b(?:Projects|Workspace|code)[\\/][^"\'\r\n*?<>|\\/]+)', th, re.IGNORECASE)
                if m_th:
                    cand = m_th.group(1).rstrip("\\/")
                    if os.path.exists(cand) and os.path.isdir(cand):
                        return cand
        return None

    def get_all_sessions(self) -> List[Dict[str, Any]]:
        """Retrieve all sessions ordered by most recent, with workspace detection & cleaning."""
        try:
            with open(self.storage_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, list):
                    needs_save = False
                    cleaned: List[Dict[str, Any]] = []
                    empty_count = 0
                    for s in data:
                        # Auto-backfill workspace_root if missing
                        if not s.get("workspace_root"):
                            detected_ws = self._detect_workspace_from_session(s)
                            if detected_ws:
                                s["workspace_root"] = detected_ws
                                s["icon"] = "📁"
                                needs_save = True

                        # Clean corrupted turns where assistant boilerplate was echoed as user goals
                        if s.get("messages"):
                            orig_len = len(s["messages"])
                            s["messages"] = [
                                m for m in s["messages"]
                                if not (m.get("role") == "user" and str(m.get("text", "")).strip() in ("تمت الإجابة على استفسارك بنجاح.", "MSG_GOAL_ANSWERED"))
                            ]
                            if len(s["messages"]) != orig_len:
                                needs_save = True

                        # Filter out excessive duplicate empty general sessions (keep all project sessions)
                        has_msgs = bool(s.get("messages"))
                        has_ws = bool(s.get("workspace_root"))
                        if not has_msgs and not has_ws:
                            empty_count += 1
                            if empty_count > 1:
                                needs_save = True
                                continue
                        cleaned.append(s)

                    if needs_save:
                        try:
                            with open(self.storage_path, "w", encoding="utf-8") as fw:
                                json.dump(cleaned, fw, ensure_ascii=False, indent=2)
                        except Exception:
                            pass
                        from pathlib import Path
                        dist_path = Path(__file__).resolve().parent.parent / "dist" / "TaliGent" / "data" / "sessions.json"
                        if dist_path.exists() and str(dist_path.resolve()) != str(Path(self.storage_path).resolve()):
                            try:
                                with open(dist_path, "w", encoding="utf-8") as fw:
                                    json.dump(cleaned, fw, ensure_ascii=False, indent=2)
                            except Exception:
                                pass
                    return cleaned
        except Exception as e:
            logger.error(f"Error loading sessions: {e}")
        return []

    def get_session(self, session_id: str) -> Optional[Dict[str, Any]]:
        """Retrieve a specific session by ID."""
        for s in self.get_all_sessions():
            if s.get("id") == session_id:
                return s
        return None

    def save_or_update_session(self, session: Dict[str, Any]):
        """Save a new session or update an existing one."""
        sessions = self.get_all_sessions()
        existing_idx = next((i for i, s in enumerate(sessions) if s.get("id") == session.get("id")), None)

        if session.get("workspace_root"):
            session["icon"] = "📁"

        if existing_idx is not None:
            sessions[existing_idx] = session
        else:
            sessions.insert(0, session)

        try:
            with open(self.storage_path, "w", encoding="utf-8") as f:
                json.dump(sessions, f, ensure_ascii=False, indent=2)
        except Exception as e:
            logger.error(f"Failed to persist session: {e}")

    def create_new_session(self, title: str = "محادثة جديدة", initial_message: Optional[str] = None, workspace_root: Optional[str] = None) -> Dict[str, Any]:
        """Create a fresh session and store it with optional workspace confinement."""
        now = datetime.datetime.now()
        session_id = f"thread-{uuid.uuid4().hex[:8]}"
        session = {
            "id": session_id,
            "title": title,
            "section": "Today",
            "timestamp": now.strftime("%Y-%m-%d %H:%M"),
            "icon": "📁" if workspace_root else "💬",
            "workspace_root": workspace_root,
            "subfolders": [],
            "messages": []
        }
        if initial_message:
            session["messages"].append({
                "role": "user",
                "text": initial_message,
                "time": now.strftime("%I:%M %p")
            })
            if len(initial_message.strip()) > 0:
                short_title = initial_message.strip().split("\n")[0][:35]
                session["title"] = short_title

        self.save_or_update_session(session)
        return session

    def search_sessions(self, query: str) -> List[Dict[str, Any]]:
        """Search sessions by query in title or message texts."""
        query_lower = query.lower().strip()
        if not query_lower:
            return self.get_all_sessions()

        results = []
        for s in self.get_all_sessions():
            title = s.get("title", "").lower()
            if query_lower in title:
                results.append(s)
                continue
            for msg in s.get("messages", []):
                if query_lower in msg.get("text", "").lower():
                    results.append(s)
        return results

    def delete_session(self, session_id: str) -> bool:
        """Permanently delete a session by ID and persist the updated list."""
        sessions = self.get_all_sessions()
        initial_len = len(sessions)
        updated = [s for s in sessions if s.get("id") != session_id]
        if len(updated) < initial_len:
            try:
                with open(self.storage_path, "w", encoding="utf-8") as f:
                    json.dump(updated, f, ensure_ascii=False, indent=2)
                logger.info(f"Deleted session: {session_id}")
                return True
            except Exception as e:
                logger.error(f"Failed to delete session {session_id}: {e}")
        return False

