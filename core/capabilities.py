import os
import re
import logging
from typing import Set, Dict, Any, Optional, Tuple, List, Callable

logger = logging.getLogger("CapabilityManager")


class SecurityScope:
    PROJECT_ONLY = "project_only"          # محصور بمجلد المشروع فقط
    READ_SYSTEM = "read_system"            # قراءة على مستوى النظام
    WRITE_EDIT = "write_edit"              # كتابة وتعديل الملفات
    DELETE_DESTRUCTIVE = "delete_ops"      # حذف الملفات والعمليات الحساسة
    FULL_YOLO = "full_yolo"                # موافقة كاملة (Full Autonomous)


class CapabilityManager:
    """
    Manages dynamic runtime permissions, workspace isolation, and capabilities for the agent:
    - Mouse control (enabled/disabled)
    - Vision perception (enabled/disabled)
    - Workspace Root Isolation (Project vs System-Wide)
    - Granular Security Scopes (Read System, Write/Edit, Delete, Full YOLO)
    - Skills & plugins
    """
    def __init__(self, mouse_enabled: bool = True, vision_enabled: bool = True):
        self.mouse_enabled = mouse_enabled
        self.vision_enabled = vision_enabled
        self.active_skills: Set[str] = set()
        self.scale_factor: float = 1.0
        self._listeners: List[Callable[..., Any]] = []

        # Workspace & Granular Security Scopes
        self.workspace_root: Optional[str] = None
        self.allow_read: bool = True              # قراءة الملفات تلقائياً
        self.allow_write: bool = True             # إنشاء ملفات جديدة تلقائياً
        self.allow_edit: bool = True              # تعديل الملفات الحالية تلقائياً
        self.allow_delete: bool = False           # حذف الملفات والعمليات الحساسة
        self.allow_system_read: bool = True       # قراءة على مستوى كامل النظام
        self.full_yolo: bool = False              # موافقة كاملة دون طلب إذن
        self.auto_compact_context: bool = True    # ضغط السياق تلقائياً
        self.compaction_threshold: int = 75       # نسبة تفعيل الضغط التلقائي (%)
        self.approved_paths: Set[str] = set()     # المسارات التي وافق عليها المستخدم صراحةً
        self.extra_roots: List[str] = []          # مجلدات إضافية مرفقة كجزء من مساحة العمل
        self.extra_roots_display: List[str] = []

    def grant_path_permission(self, target_path: str, action: str = "read"):
        """Record explicit user permission for a path and action."""
        if target_path:
            try:
                norm_p = os.path.normcase(os.path.abspath(target_path))
                self.approved_paths.add(norm_p)
                parent_dir = os.path.dirname(norm_p)
                if parent_dir:
                    self.approved_paths.add(parent_dir)
            except Exception:
                pass
        if action == "read":
            self.allow_read = True
            self.allow_system_read = True
        elif action == "write":
            self.allow_write = True
        elif action == "edit":
            self.allow_edit = True
        elif action == "delete":
            self.allow_delete = True

    @property
    def control_mouse(self) -> bool:
        return self.mouse_enabled

    @control_mouse.setter
    def control_mouse(self, val: bool):
        self.mouse_enabled = bool(val)

    def subscribe(self, callback: Callable[..., Any]):
        if callback not in self._listeners:
            self._listeners.append(callback)

    def _notify(self):
        for cb in self._listeners:
            try:
                cb(self.mouse_enabled, self.vision_enabled)
            except Exception:
                pass

    def set_workspace(self, path: Optional[str]) -> str:
        """Set or clear active project workspace isolation without silently overriding user security/vision toggles."""
        if path:
            norm = os.path.abspath(path)
            self.workspace_root = norm
            msg = f"تم تفعيل وضع المشروع المعزول: {norm}"
        else:
            self.workspace_root = None
            msg = "تم التحويل إلى وضع المحادثة العامة (وصول لكامل النظام)"
        logger.info(msg)
        self._notify()
        return msg

    def set_security_scopes(
        self,
        allow_read: Optional[bool] = None,
        allow_write: Optional[bool] = None,
        allow_edit: Optional[bool] = None,
        allow_delete: Optional[bool] = None,
        allow_system_read: Optional[bool] = None,
        full_yolo: Optional[bool] = None
    ):
        """Update granular security flags."""
        if allow_read is not None:
            self.allow_read = allow_read
        if allow_write is not None:
            self.allow_write = allow_write
        if allow_edit is not None:
            self.allow_edit = allow_edit
        if allow_delete is not None:
            self.allow_delete = allow_delete
        if allow_system_read is not None:
            self.allow_system_read = allow_system_read
        if full_yolo is not None:
            self.full_yolo = full_yolo
        logger.info(
            f"Security Scopes Updated: read={self.allow_read}, write={self.allow_write}, "
            f"edit={self.allow_edit}, delete={self.allow_delete}, sys_read={self.allow_system_read}, yolo={self.full_yolo}"
        )

    def set_extra_roots(self, roots) -> None:
        """Additional user-attached folders treated as part of the project workspace."""
        clean = []
        clean_display = []
        seen = set()
        for r in roots or []:
            try:
                if r:
                    abs_p = os.path.abspath(str(r))
                    norm_p = os.path.normcase(abs_p)
                    if norm_p not in seen:
                        seen.add(norm_p)
                        clean.append(norm_p)
                        clean_display.append(abs_p)
            except Exception:
                pass
        self.extra_roots = clean
        self.extra_roots_display = clean_display
        logger.info(f"Extra workspace roots: {clean_display}")

    def is_path_in_workspace(self, target_path: str) -> bool:
        """Check whether target_path resides within workspace_root or an attached extra root."""
        raw = str(target_path or "").strip()
        if not raw:
            return not self.workspace_root
        try:
            if os.path.isabs(raw):
                norm_t = os.path.normcase(os.path.abspath(raw))
                for er in getattr(self, "extra_roots", []) or []:
                    if os.path.commonpath([er, norm_t]) == er:
                        return True
            else:
                # Also match relative paths starting with an extra root's folder name (e.g. 'OtherProj/file.py')
                norm_rel = raw.replace("\\", "/").lstrip("./")
                for er in getattr(self, "extra_roots", []) or []:
                    er_base = os.path.basename(er)
                    if er_base and (norm_rel.lower() == er_base.lower() or norm_rel.lower().startswith(er_base.lower() + "/")):
                        return True
        except Exception:
            pass
        if not self.workspace_root:
            return True
        try:
            norm_root = os.path.normcase(os.path.abspath(self.workspace_root))
            if not os.path.isabs(raw):
                resolved_target = os.path.join(self.workspace_root, raw)
            else:
                resolved_target = raw
            norm_target = os.path.normcase(os.path.abspath(resolved_target))
            return os.path.commonpath([norm_root, norm_target]) == norm_root
        except Exception:
            return False

    def is_path_allowed(self, target_path: str, action: str = "read") -> Tuple[bool, str]:
        """
        Validate file operations against workspace isolation and security scopes.
        Returns (is_allowed, reason).
        """
        if self.full_yolo:
            return True, "YOLO mode enabled"

        try:
            resolved_check = os.path.join(self.workspace_root, target_path) if (self.workspace_root and not os.path.isabs(target_path)) else target_path
            norm_check = os.path.normcase(os.path.abspath(resolved_check))
            for appr in self.approved_paths:
                if norm_check == appr or os.path.commonpath([appr, norm_check]) == appr:
                    return True, "Approved by user"
        except Exception:
            pass

        in_ws = self.is_path_in_workspace(target_path)

        if action == "read":
            if not self.allow_read:
                return False, f"قراءة الملفات التلقائية غير مُمكّنة وتتطلب إذنك للمسار: '{target_path}'"
            if in_ws:
                return True, "Path inside project workspace"
            if self.allow_system_read:
                return True, "System-wide read access permitted"
            return False, f"المسار '{target_path}' يقع خارج مجلد المشروع المعزول. يلزم إذن صريح لقراءة ملفات النظام."

        if action == "write":
            if not self.allow_write:
                return False, f"إنشاء وكتابة ملفات جديدة غير مُمكّنة تلقائياً وتتطلب إذنك للمسار: '{target_path}'"
            if not in_ws:
                return False, f"المسار '{target_path}' خارج مجلد المشروع المعزول. لا يمكن الإنشاء خارجه دون إذن."
            return True, "Allowed"

        if action == "edit":
            if not self.allow_edit:
                return False, f"تعديل الملفات غير مُمكّن تلقائياً ويتطلب إذنك للمسار: '{target_path}'"
            if not in_ws:
                return False, f"المسار '{target_path}' خارج مجلد المشروع المعزول. لا يمكن التعديل خارجه دون إذن."
            return True, "Allowed"

        if action == "delete":
            if not self.allow_delete:
                return False, f"عمليات الحذف ('{target_path}') مقيدة وتتطلب موافقتك الصريحة."
            if not in_ws:
                return False, f"لا يمكن حذف عناصر خارج مجلد المشروع ('{target_path}')."
            return True, "Allowed"

        return True, "Allowed"

    def check_command_safety(self, command: str) -> Tuple[bool, str]:
        """
        Inspect terminal/PowerShell command for destructive commands outside allowed scopes.
        """
        if self.full_yolo:
            return True, "YOLO"

        cmd_lower = command.lower()

        # Destructive patterns
        destructive_patterns = [
            r"\brm\b", r"\bdel\b", r"\brmdir\b", r"\bremove-item\b",
            r"\bformat\b", r"\bdiskpart\b", r"\bdrop\s+database\b"
        ]
        is_destructive = any(re.search(pat, cmd_lower) for pat in destructive_patterns)

        if is_destructive and not self.allow_delete:
            return False, "يتضمن الأمر عملية حذف أو إجراء حساس يتطلب إذنك المسبق."

        return True, "OK"

    def toggle_mouse(self, enabled: bool) -> str:
        self.mouse_enabled = enabled
        status = "ENABLED" if enabled else "DISABLED"
        logger.info(f"Mouse control is now {status}.")
        self._notify()
        return f"[OK] Mouse control {status}."

    def toggle_vision(self, enabled: bool) -> str:
        self.vision_enabled = enabled
        status = "ENABLED" if enabled else "DISABLED"
        logger.info(f"Vision perception is now {status}.")
        self._notify()
        return f"[OK] Vision perception {status}."

    def enable_skill(self, skill_name: str) -> str:
        skill = skill_name.strip().lower()
        if skill:
            self.active_skills.add(skill)
            return f"[OK] Skill '{skill}' enabled."
        return "[ERROR] Skill name cannot be empty."

    def disable_skill(self, skill_name: str) -> str:
        skill = skill_name.strip().lower()
        if skill in self.active_skills:
            self.active_skills.remove(skill)
            return f"[OK] Skill '{skill}' disabled."
        return f"[INFO] Skill '{skill}' was not active."

    def handle_command(self, cmd_text: str) -> Optional[str]:
        """Process slash commands. Returns feedback message if handled, or None if it's a normal goal."""
        text = (cmd_text or "").strip()
        if not text.startswith("/"):
            return None
        
        parts = text.split(maxsplit=1)
        cmd = parts[0].lower()
        arg = parts[1].strip() if len(parts) > 1 else ""

        if cmd in ("/mouse-enable", "/enable-mouse"):
            return self.toggle_mouse(True)
        elif cmd in ("/mouse-disable", "/disable-mouse"):
            return self.toggle_mouse(False)
        elif cmd in ("/vision-enable", "/enable-vision"):
            return self.toggle_vision(True)
        elif cmd in ("/vision-disable", "/disable-vision"):
            return self.toggle_vision(False)
        elif cmd in ("/skill-enable", "/enable-skill"):
            return self.enable_skill(arg)
        elif cmd in ("/skill-disable", "/disable-skill"):
            return self.disable_skill(arg)
        elif cmd in ("/status", "/caps"):
            return self.get_status_text()
        elif cmd in ("/calibrate", "/calib", "/screen-calibrate"):
            from core.calibration import calibration_manager
            from core.strings import MSG_CALIBRATION_LAUNCHING
            if calibration_manager.calibration_callback:
                calibration_manager.calibration_callback()
                return MSG_CALIBRATION_LAUNCHING
            return f"معلومات الشاشة الحالية: {calibration_manager.screen_width}x{calibration_manager.screen_height} | معاير: {calibration_manager.is_calibrated}"
        elif cmd in ("/tools", "/capabilities"):
            from core.strings import TOOLS_LIST_TEXT
            return TOOLS_LIST_TEXT
        elif cmd in ("/help", "/commands"):
            from core.strings import SLASH_COMMANDS_HELP
            return SLASH_COMMANDS_HELP
        else:
            return f"[WARNING] Unknown command '{cmd}'. Type /help for available commands."

    def get_status_text(self) -> str:
        m_status = "ENABLED" if self.mouse_enabled else "DISABLED"
        v_status = "ENABLED" if self.vision_enabled else "DISABLED"
        skills = ", ".join(sorted(self.active_skills)) if self.active_skills else "(none)"
        ws_info = self.workspace_root if self.workspace_root else "General System (No isolation)"
        return (
            f"=== AGENT CAPABILITY & SECURITY STATUS ===\n"
            f"- Workspace:       [{ws_info}]\n"
            f"- System Read:     [{'ENABLED' if self.allow_system_read else 'RESTRICTED'}]\n"
            f"- Read Files:      [{'ENABLED' if self.allow_read else 'RESTRICTED'}]\n"
            f"- Write Files:     [{'ENABLED' if self.allow_write else 'RESTRICTED'}]\n"
            f"- Edit Files:      [{'ENABLED' if self.allow_edit else 'RESTRICTED'}]\n"
            f"- Delete Ops:      [{'ENABLED' if self.allow_delete else 'RESTRICTED'}]\n"
            f"- Full YOLO:       [{'ENABLED' if self.full_yolo else 'DISABLED'}]\n"
            f"- Mouse Control:   [{m_status}]\n"
            f"- Vision Screen:   [{v_status}]\n"
            f"- Active Skills:   {skills}\n"
            f"=========================================="
        )


capabilities = CapabilityManager()
