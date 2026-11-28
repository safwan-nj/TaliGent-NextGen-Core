import json
import os
import time
from pathlib import Path
from typing import Any, Dict, List, Optional


class TaskStore:
    """Clean, regex-free storage for verbatim user specs (.taligent/spec.md) and staged plans (.taligent/plan.json)."""

    PLAN_DIR = ".taligent"
    PLAN_FILE = "plan.json"
    SPEC_FILE = "spec.md"

    @staticmethod
    def default_state() -> Dict[str, Any]:
        return {
            "objective": "",
            "spec_file": "",
            "rules": [],
            "tasks": [],
            "completed_log": [],
            "updated_at": time.time(),
        }

    @classmethod
    def _taligent_dir(cls, workspace_root: Optional[str]) -> Optional[Path]:
        if not workspace_root:
            return None
        ws = Path(workspace_root)
        if not ws.exists() or not ws.is_dir():
            return None
        return ws / cls.PLAN_DIR

    @classmethod
    def plan_path(cls, workspace_root: Optional[str]) -> Optional[Path]:
        d = cls._taligent_dir(workspace_root)
        return (d / cls.PLAN_FILE) if d else None

    @classmethod
    def spec_path(cls, workspace_root: Optional[str]) -> Optional[Path]:
        d = cls._taligent_dir(workspace_root)
        return (d / cls.SPEC_FILE) if d else None

    @classmethod
    def _normalize_task(cls, item: Any, index: int) -> Optional[Dict[str, Any]]:
        valid_statuses = {"pending", "in_progress", "done", "failed", "skipped"}
        if isinstance(item, str):
            title = item.strip()
            if not title:
                return None
            return {
                "id": str(index),
                "title": title[:160],
                "details": "",
                "files": [],
                "verify": "",
                "status": "pending",
                "result": "",
            }
        if not isinstance(item, dict):
            return None
        title = str(item.get("title") or item.get("description") or item.get("name") or "").strip()
        if not title:
            return None
        tid = str(item.get("id") or item.get("step_id") or index).strip() or str(index)
        status = str(item.get("status") or "pending").strip().lower()
        if status not in valid_statuses:
            status = "pending"
        raw_files = item.get("files")
        files = [str(f).strip() for f in raw_files if str(f).strip()] if isinstance(raw_files, list) else []
        return {
            "id": tid,
            "title": title[:160],
            "details": str(item.get("details") or item.get("notes") or "").strip()[:1200],
            "files": files[:12],
            "verify": str(item.get("verify") or "").strip()[:400],
            "status": status,
            "result": str(item.get("result") or "").strip()[:500],
        }

    @classmethod
    def _normalize_state(cls, raw: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        st = cls.default_state()
        if not isinstance(raw, dict):
            return st
        st["objective"] = str(raw.get("objective") or "").strip()[:400]
        st["spec_file"] = str(raw.get("spec_file") or "").strip()
        raw_rules = raw.get("rules")
        if isinstance(raw_rules, list):
            st["rules"] = [str(r).strip() for r in raw_rules if str(r).strip()][:16]
        raw_log = raw.get("completed_log")
        if isinstance(raw_log, list):
            st["completed_log"] = [str(x).strip()[:280] for x in raw_log if str(x).strip()][-16:]
        raw_tasks = raw.get("tasks")
        if isinstance(raw_tasks, list):
            tasks: List[Dict[str, Any]] = []
            for idx, item in enumerate(raw_tasks[:12], 1):
                norm = cls._normalize_task(item, idx)
                if norm:
                    tasks.append(norm)
            st["tasks"] = tasks
        if raw.get("_spec_text"):
            st["_spec_text"] = str(raw["_spec_text"])
        st["updated_at"] = float(raw.get("updated_at") or time.time())
        return st

    @classmethod
    def load(cls, workspace_root: Optional[str], fallback_state: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        p = cls.plan_path(workspace_root)
        if p and p.is_file():
            try:
                data = json.loads(p.read_text(encoding="utf-8-sig"))
                st = cls._normalize_state(data)
                if not st["spec_file"]:
                    sp = cls.spec_path(workspace_root)
                    if sp and sp.is_file():
                        st["spec_file"] = f"{cls.PLAN_DIR}/{cls.SPEC_FILE}"
                return st
            except Exception:
                pass
        st = cls._normalize_state(fallback_state)
        sp = cls.spec_path(workspace_root)
        if sp and sp.is_file() and not st["spec_file"]:
            st["spec_file"] = f"{cls.PLAN_DIR}/{cls.SPEC_FILE}"
        return st

    @classmethod
    def save(
        cls,
        state: Dict[str, Any],
        workspace_root: Optional[str],
        fallback_state: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        st = cls._normalize_state(state)
        st["updated_at"] = time.time()
        p = cls.plan_path(workspace_root)
        if p:
            p.parent.mkdir(parents=True, exist_ok=True)
            disk_st = {k: v for k, v in st.items() if k != "_spec_text"}
            tmp = p.with_suffix(".tmp")
            tmp.write_text(json.dumps(disk_st, ensure_ascii=False, indent=2), encoding="utf-8")
            os.replace(tmp, p)
        if isinstance(fallback_state, dict):
            fallback_state.clear()
            fallback_state.update(st)
        return st

    @classmethod
    def save_spec(
        cls,
        spec_text: str,
        workspace_root: Optional[str],
        fallback_state: Optional[Dict[str, Any]] = None,
        overwrite: bool = False,
    ) -> str:
        clean = str(spec_text or "").strip()
        if not clean:
            return ""
        st = cls.load(workspace_root, fallback_state=fallback_state)
        sp = cls.spec_path(workspace_root)
        rel_ref = f"{cls.PLAN_DIR}/{cls.SPEC_FILE}"
        if sp:
            sp.parent.mkdir(parents=True, exist_ok=True)
            if overwrite or not sp.is_file():
                sp.write_text(clean, encoding="utf-8")
            st["spec_file"] = rel_ref
            if not st["objective"]:
                first_line = next((ln.strip(" #-*") for ln in clean.splitlines() if ln.strip()), "")
                st["objective"] = first_line[:220]
            cls.save(st, workspace_root, fallback_state=fallback_state)
            return rel_ref
        if isinstance(fallback_state, dict):
            if overwrite or not st.get("_spec_text"):
                st["_spec_text"] = clean
            if not st["objective"]:
                first_line = next((ln.strip(" #-*") for ln in clean.splitlines() if ln.strip()), "")
                st["objective"] = first_line[:220]
            cls.save(st, None, fallback_state=fallback_state)
        return "_session_spec"

    @classmethod
    def read_spec(
        cls,
        workspace_root: Optional[str],
        fallback_state: Optional[Dict[str, Any]] = None,
        max_chars: int = 0,
    ) -> str:
        sp = cls.spec_path(workspace_root)
        txt = ""
        if sp and sp.is_file():
            try:
                txt = sp.read_text(encoding="utf-8", errors="replace").strip()
            except Exception:
                txt = ""
        elif isinstance(fallback_state, dict):
            txt = str(fallback_state.get("_spec_text") or "").strip()
        if max_chars > 0 and len(txt) > max_chars:
            return txt[:max_chars].rstrip() + "\n... [use read_file on .taligent/spec.md for full text]"
        return txt

    @classmethod
    def append_spec(
        cls,
        spec_text: str,
        workspace_root: Optional[str],
        fallback_state: Optional[Dict[str, Any]] = None,
    ) -> str:
        clean = str(spec_text or "").strip()
        if not clean:
            return ""
        existing = cls.read_spec(workspace_root, fallback_state=fallback_state)
        if not existing:
            return cls.save_spec(clean, workspace_root, fallback_state=fallback_state, overwrite=True)
        if clean not in existing:
            merged = existing.rstrip() + "\n\n## Follow-up Requirement\n" + clean
            return cls.save_spec(merged, workspace_root, fallback_state=fallback_state, overwrite=True)
        sp = cls.spec_path(workspace_root)
        return f"{cls.PLAN_DIR}/{cls.SPEC_FILE}" if sp else "_session_spec"

    @classmethod
    def set_plan(
        cls,
        objective: str,
        tasks: List[Any],
        rules: Optional[List[str]] = None,
        workspace_root: Optional[str] = None,
        fallback_state: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        st = cls.load(workspace_root, fallback_state=fallback_state)
        log = list(st.get("completed_log") or [])
        for old_t in st.get("tasks") or []:
            if old_t.get("status") == "done":
                res_tail = f" — {old_t['result'].splitlines()[0][:120]}" if old_t.get("result") else ""
                entry = f"[Stage done] {old_t['id']}. {old_t['title']}{res_tail}".strip()[:280]
                if entry and entry not in log:
                    log.append(entry)
        st["completed_log"] = log[-16:]

        if objective:
            st["objective"] = str(objective).strip()[:400]
        if rules is not None:
            merged_rules: List[str] = []
            seen_rules = set()
            for r in list(st.get("rules") or []) + list(rules):
                clean_r = str(r).strip()
                key = clean_r.lower()
                if clean_r and key not in seen_rules:
                    seen_rules.add(key)
                    merged_rules.append(clean_r)
            st["rules"] = merged_rules[:16]
        norm_tasks: List[Dict[str, Any]] = []
        for idx, item in enumerate(tasks or [], 1):
            norm = cls._normalize_task(item, idx)
            if norm:
                norm_tasks.append(norm)
        st["tasks"] = norm_tasks[:12]
        return cls.save(st, workspace_root, fallback_state=fallback_state)

    @classmethod
    def record_milestone(
        cls,
        entry: str,
        workspace_root: Optional[str] = None,
        fallback_state: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        st = cls.load(workspace_root, fallback_state=fallback_state)
        clean = str(entry or "").strip()[:280]
        if clean:
            log = list(st.get("completed_log") or [])
            if not log or log[-1] != clean:
                log.append(clean)
            st["completed_log"] = log[-16:]
            return cls.save(st, workspace_root, fallback_state=fallback_state)
        return st

    @classmethod
    def update_task(
        cls,
        task_id: str,
        status: str,
        result: str = "",
        workspace_root: Optional[str] = None,
        fallback_state: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        st = cls.load(workspace_root, fallback_state=fallback_state)
        valid_statuses = {"pending", "in_progress", "done", "failed", "skipped"}
        clean_status = str(status or "done").strip().lower()
        if clean_status not in valid_statuses:
            clean_status = "done"
        target_id = str(task_id or "").strip()
        matched = False
        for t in st["tasks"]:
            if str(t.get("id")) == target_id:
                t["status"] = clean_status
                if result:
                    t["result"] = str(result).strip()[:500]
                matched = True
                break
        if not matched and target_id.isdigit():
            pos = int(target_id) - 1
            if 0 <= pos < len(st["tasks"]):
                st["tasks"][pos]["status"] = clean_status
                if result:
                    st["tasks"][pos]["result"] = str(result).strip()[:500]
        return cls.save(st, workspace_root, fallback_state=fallback_state)

    @classmethod
    def add_rule(
        cls,
        rule: str,
        workspace_root: Optional[str] = None,
        fallback_state: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        st = cls.load(workspace_root, fallback_state=fallback_state)
        clean = str(rule or "").strip()
        if clean and clean.lower() not in {r.lower() for r in st["rules"]}:
            st["rules"].append(clean)
            st["rules"] = st["rules"][-16:]
        return cls.save(st, workspace_root, fallback_state=fallback_state)

    @classmethod
    def remove_rule(
        cls,
        rule: str,
        workspace_root: Optional[str] = None,
        fallback_state: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        st = cls.load(workspace_root, fallback_state=fallback_state)
        needle = str(rule or "").strip().lower()
        if needle:
            st["rules"] = [r for r in st["rules"] if needle not in r.lower()]
        return cls.save(st, workspace_root, fallback_state=fallback_state)

    @classmethod
    def clear(
        cls,
        workspace_root: Optional[str] = None,
        fallback_state: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        st = cls.default_state()
        p = cls.plan_path(workspace_root)
        if p and p.is_file():
            try:
                p.unlink()
            except Exception:
                pass
        if isinstance(fallback_state, dict):
            fallback_state.clear()
            fallback_state.update(st)
        return st

    @classmethod
    def next_pending_task(cls, state: Optional[Dict[str, Any]], include_failed: bool = False) -> Optional[Dict[str, Any]]:
        st = cls._normalize_state(state)
        allowed = ("in_progress", "failed", "pending") if include_failed else ("in_progress", "pending")
        for t in st["tasks"]:
            if t.get("status") in allowed:
                return t
        return None

    @classmethod
    def has_incomplete_plan(cls, state: Optional[Dict[str, Any]], include_failed: bool = True) -> bool:
        return cls.next_pending_task(state, include_failed=include_failed) is not None

    @classmethod
    def render_summary(cls, state: Optional[Dict[str, Any]]) -> str:
        st = cls._normalize_state(state)
        if not (st["objective"] or st["spec_file"] or st["rules"] or st["tasks"] or st["completed_log"]):
            return ""
        lines: List[str] = []
        if st["objective"]:
            lines.append(f"Objective: {st['objective']}")
        if st["spec_file"]:
            lines.append(f"Spec file: {st['spec_file']} (use read_file on this path for exact requirements)")
        if st["rules"]:
            lines.append("Rules:")
            for r in st["rules"]:
                lines.append(f"- {r}")
        if st["completed_log"]:
            lines.append("Recent Verified Work:")
            for item in st["completed_log"][-6:]:
                lines.append(f"- {item}")
        if st["tasks"]:
            lines.append("Plan Stages:")
            sym = {"done": "[x]", "in_progress": "[>]", "failed": "[!]", "skipped": "[-]", "pending": "[ ]"}
            for t in st["tasks"]:
                res_s = f" — {t['result'].splitlines()[0][:120]}" if t.get("result") else ""
                lines.append(f"{sym.get(t['status'], '[ ]')} {t['id']}. {t['title']}{res_s}")
        return "\n".join(lines)
