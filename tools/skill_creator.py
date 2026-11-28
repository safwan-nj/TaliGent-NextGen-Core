import os
import sys
import ast
import builtins
import functools
import json
import logging
import inspect
import importlib.util
from pathlib import Path
from typing import Dict, Any, Optional, Callable, List, Tuple, Set

logger = logging.getLogger("SkillManager")

SKILLS_DIR = Path(__file__).resolve().parent.parent / "data" / "custom_skills"
MANIFEST_FILE = SKILLS_DIR / "skills_manifest.json"


class SkillManager:
    """
    Self-Evolving Skill Engine for TaliGent-NextGen.
    Enables the assistant to write new executable Python tools, validate them,
    save them persistently to data/custom_skills/, and register them dynamically
    into the active ToolRegistry without restarting the application.
    """
    def __init__(self, tool_registry: Any = None):
        self.tool_registry = tool_registry
        SKILLS_DIR.mkdir(parents=True, exist_ok=True)
        if not MANIFEST_FILE.exists():
            with open(MANIFEST_FILE, "w", encoding="utf-8") as f:
                json.dump({"skills": []}, f, indent=2, ensure_ascii=False)

    def validate_code(self, code: str) -> Tuple[bool, str]:
        """Validate code syntax using AST parsing."""
        try:
            ast.parse(code)
            return True, "Syntax is valid."
        except SyntaxError as e:
            return False, f"SyntaxError on line {e.lineno}: {e.msg}"
        except Exception as e:
            return False, f"Validation failed: {str(e)}"

    @staticmethod
    def _collect_target_names(target: ast.AST, out: Set[str]) -> None:
        if isinstance(target, ast.Name):
            out.add(target.id)
        elif isinstance(target, (ast.Tuple, ast.List)):
            for elt in target.elts:
                SkillManager._collect_target_names(elt, out)
        elif isinstance(target, ast.Starred):
            SkillManager._collect_target_names(target.value, out)

    @staticmethod
    def _find_entrypoint_ast(tree: ast.Module, clean_name: str) -> Optional[ast.AST]:
        fns = [
            node for node in tree.body
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        ]
        by_name = {fn.name: fn for fn in fns}
        for pref in (clean_name, "run", "execute", "main"):
            if pref in by_name:
                return by_name[pref]
        for fn in fns:
            if not fn.name.startswith("_"):
                return fn
        return None

    def validate_skill_quality(self, code: str, clean_name: str) -> Tuple[bool, str]:
        """Validate that skill code is non-stub, free of undefined names, and not a ComfyUI /prompt wrapper."""
        try:
            tree = ast.parse(code)
        except SyntaxError as e:
            return False, f"SyntaxError on line {e.lineno}: {e.msg}"
        except Exception as e:
            return False, f"Validation failed: {e}"

        low = (code or "").lower()
        is_comfy_prompt_wrapper = (
            ":8188/prompt" in low
            or (
                "/prompt" in low
                and any(tok in low for tok in ("requests.post", "urlopen", "urllib.request", "httpx", "http://12", "127.0.0.1", "localhost"))
            )
            or (
                "loadcheckpoint" in low
                and any(tok in low for tok in ("workflow", "patch", "class_type", "node"))
            )
        )
        if is_comfy_prompt_wrapper:
            return (
                False,
                "Do NOT create custom skills to bypass ComfyUI workflow errors or POST raw JSON to :8188/prompt. "
                "Use built-in comfyui_studio_run(mode=..., prompt=..., image_path=...) without the broken workflow_path.",
            )

        if "placeholder for logic" in low or "# placeholder" in low:
            return False, "Skill code contains placeholder stub markers and no real implementation."

        entry_fn = self._find_entrypoint_ast(tree, clean_name)
        if entry_fn is None:
            return False, f"No entrypoint function found in skill code. Define 'def {clean_name}(...)' or 'def run(...)'."

        # Strip optional leading docstring
        body_stmts = list(getattr(entry_fn, "body", []) or [])
        if (
            body_stmts
            and isinstance(body_stmts[0], ast.Expr)
            and isinstance(body_stmts[0].value, ast.Constant)
            and isinstance(body_stmts[0].value.value, str)
        ):
            body_stmts = body_stmts[1:]

        if not body_stmts:
            return False, f"Skill entrypoint '{entry_fn.name}' has an empty body."

        # Detect trivial stub / constant-only bodies (e.g., `pass`, `...`, `return True`)
        has_call = any(isinstance(n, ast.Call) for st in body_stmts for n in ast.walk(st))
        all_trivial = all(
            isinstance(st, ast.Pass)
            or (isinstance(st, ast.Expr) and isinstance(st.value, ast.Constant))
            or (isinstance(st, ast.Return) and (st.value is None or isinstance(st.value, ast.Constant)))
            for st in body_stmts
        )
        if all_trivial and not has_call:
            return False, f"Skill entrypoint '{entry_fn.name}' is a stub/no-op (`pass` or constant return without executing work)."

        # Lightweight undefined-variable check inside entrypoint
        bound: Set[str] = set(dir(builtins)) | {"__name__", "__file__", "__doc__", "__package__"}
        for top in tree.body:
            if isinstance(top, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                bound.add(top.name)
            elif isinstance(top, ast.Assign):
                for tgt in top.targets:
                    self._collect_target_names(tgt, bound)
            elif isinstance(top, ast.AnnAssign):
                self._collect_target_names(top.target, bound)
            elif isinstance(top, ast.AugAssign):
                self._collect_target_names(top.target, bound)
            elif isinstance(top, (ast.Import, ast.ImportFrom)):
                for al in top.names:
                    bound.add(al.asname or al.name.split(".")[0])

        args_obj = entry_fn.args
        for a in (
            list(getattr(args_obj, "posonlyargs", []))
            + list(getattr(args_obj, "args", []))
            + list(getattr(args_obj, "kwonlyargs", []))
        ):
            bound.add(a.arg)
        if args_obj.vararg:
            bound.add(args_obj.vararg.arg)
        if args_obj.kwarg:
            bound.add(args_obj.kwarg.arg)

        for node in ast.walk(entry_fn):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                bound.add(node.name)
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    fa = node.args
                    for a in list(getattr(fa, "posonlyargs", [])) + list(fa.args) + list(fa.kwonlyargs):
                        bound.add(a.arg)
                    if fa.vararg:
                        bound.add(fa.vararg.arg)
                    if fa.kwarg:
                        bound.add(fa.kwarg.arg)
            elif isinstance(node, ast.Lambda):
                la = node.args
                for a in list(getattr(la, "posonlyargs", [])) + list(la.args) + list(la.kwonlyargs):
                    bound.add(a.arg)
                if la.vararg:
                    bound.add(la.vararg.arg)
                if la.kwarg:
                    bound.add(la.kwarg.arg)
            elif isinstance(node, ast.Assign):
                for tgt in node.targets:
                    self._collect_target_names(tgt, bound)
            elif isinstance(node, (ast.AugAssign, ast.AnnAssign)):
                self._collect_target_names(node.target, bound)
            elif isinstance(node, (ast.For, ast.AsyncFor)):
                self._collect_target_names(node.target, bound)
            elif isinstance(node, ast.comprehension):
                self._collect_target_names(node.target, bound)
            elif isinstance(node, (ast.With, ast.AsyncWith)):
                for item in node.items:
                    if item.optional_vars is not None:
                        self._collect_target_names(item.optional_vars, bound)
            elif isinstance(node, ast.ExceptHandler) and node.name:
                bound.add(node.name)
            elif isinstance(node, ast.NamedExpr):
                bound.add(node.target.id)
            elif isinstance(node, (ast.Global, ast.Nonlocal)):
                bound.update(node.names)
            elif isinstance(node, (ast.Import, ast.ImportFrom)):
                for al in node.names:
                    bound.add(al.asname or al.name.split(".")[0])
            elif hasattr(ast, "MatchAs") and isinstance(node, ast.MatchAs) and node.name:
                bound.add(node.name)
            elif hasattr(ast, "MatchStar") and isinstance(node, ast.MatchStar) and node.name:
                bound.add(node.name)

        for node in ast.walk(entry_fn):
            if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load):
                if node.id not in bound:
                    return False, f"Undefined variable '{node.id}' in skill entrypoint '{entry_fn.name}'."

        return True, "Skill quality checks passed."

    @staticmethod
    def _wrap_skill_handler(handler: Callable, clean_name: str) -> Callable:
        """Filter unknown extra kwargs when skill doesn't declare **kwargs and reject empty return values."""
        try:
            sig = inspect.signature(handler)
            accepts_kwargs = any(p.kind == inspect.Parameter.VAR_KEYWORD for p in sig.parameters.values())
            allowed_params = set(sig.parameters.keys())
        except Exception:
            accepts_kwargs = True
            allowed_params = set()

        def _prep_kwargs(kw: Dict[str, Any]) -> Dict[str, Any]:
            if accepts_kwargs:
                return kw
            return {k: v for k, v in kw.items() if k in allowed_params}

        def _norm_result(res: Any) -> Any:
            if res is None or (isinstance(res, str) and not res.strip()):
                return {"ok": False, "error": f"Custom skill '{clean_name}' returned empty output."}
            return res

        if inspect.iscoroutinefunction(handler):
            @functools.wraps(handler)
            async def _async_wrapped(**kwargs: Any) -> Any:
                return _norm_result(await handler(**_prep_kwargs(kwargs)))
            return _async_wrapped

        @functools.wraps(handler)
        def _sync_wrapped(**kwargs: Any) -> Any:
            return _norm_result(handler(**_prep_kwargs(kwargs)))
        return _sync_wrapped

    def create_skill(
        self,
        name: str,
        code: str,
        description: str,
        args_schema: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Dynamically author, test, and register a new tool into TaliGent.
        
        Args:
            name: Identifier name for the tool (e.g. 'download_youtube_audio', 'summarize_clipboard').
            code: Standalone Python script containing a function with the same name or 'run'.
            description: Concise description of what the skill does and its parameters.
            args_schema: Optional dictionary describing expected arguments.
        """
        clean_name = name.strip().lower().replace("-", "_")
        if not clean_name.isidentifier():
            return {
                "ok": False,
                "error": f"Invalid skill name '{name}'. Must be a valid Python identifier (letters, digits, underscores)."
            }

        # 1. Syntax & Quality Validation
        is_valid, validation_msg = self.validate_code(code)
        if not is_valid:
            return {"ok": False, "error": f"Skill validation failed: {validation_msg}"}

        q_ok, q_msg = self.validate_skill_quality(code, clean_name)
        if not q_ok:
            return {"ok": False, "error": f"Skill quality check rejected '{clean_name}': {q_msg}"}

        # 2. Persist to data/custom_skills/<name>.py
        skill_file = SKILLS_DIR / f"{clean_name}.py"
        try:
            skill_file.write_text(code, encoding="utf-8")
        except Exception as e:
            return {"ok": False, "error": f"Failed to save skill script: {e}"}

        # 3. Dynamic Import & Verification
        try:
            spec = importlib.util.spec_from_file_location(clean_name, str(skill_file))
            if not spec or not spec.loader:
                return {"ok": False, "error": "Failed to create module specification for skill."}
            
            module = importlib.util.module_from_spec(spec)
            sys.modules[f"custom_skills.{clean_name}"] = module
            spec.loader.exec_module(module)

            # Find callable handler: priority clean_name -> run -> execute -> main -> first callable
            handler: Optional[Callable] = None
            if hasattr(module, clean_name) and callable(getattr(module, clean_name)):
                handler = getattr(module, clean_name)
            elif hasattr(module, "run") and callable(getattr(module, "run")):
                handler = getattr(module, "run")
            elif hasattr(module, "execute") and callable(getattr(module, "execute")):
                handler = getattr(module, "execute")
            elif hasattr(module, "main") and callable(getattr(module, "main")):
                handler = getattr(module, "main")
            else:
                for attr_name in dir(module):
                    if not attr_name.startswith("_"):
                        attr = getattr(module, attr_name)
                        if callable(attr) and inspect.isfunction(attr):
                            handler = attr
                            break

            if not handler:
                return {
                    "ok": False,
                    "error": f"No entrypoint function found in skill code. Define 'def {clean_name}(...)' or 'def run(...)'."
                }

        except Exception as e:
            logger.error(f"Error loading skill module: {e}")
            return {"ok": False, "error": f"Runtime error while loading skill module: {str(e)}"}

        # 4. Register into ToolRegistry
        if self.tool_registry:
            self.tool_registry.register(clean_name, self._wrap_skill_handler(handler, clean_name))
            logger.info(f"Registered new self-evolved skill: '{clean_name}'")

        # 5. Update Manifest
        try:
            manifest_data = {"skills": []}
            if MANIFEST_FILE.exists():
                with open(MANIFEST_FILE, "r", encoding="utf-8") as f:
                    manifest_data = json.load(f)

            skills_list = [s for s in manifest_data.get("skills", []) if s.get("name") != clean_name]
            skills_list.append({
                "name": clean_name,
                "file": f"{clean_name}.py",
                "description": description,
                "schema": args_schema or {},
                "created_at": str(os.path.getmtime(str(skill_file)))
            })
            manifest_data["skills"] = skills_list

            with open(MANIFEST_FILE, "w", encoding="utf-8") as f:
                json.dump(manifest_data, f, indent=2, ensure_ascii=False)

        except Exception as e:
            logger.warning(f"Could not update manifest: {e}")

        return {
            "ok": True,
            "output": f"✓ تم بنجاح إنشاء المهارة الجديدة '{clean_name}' وتسجيلها في ترسانة أدوات TaliGent بنجاح!"
        }

    def load_all_custom_skills(self) -> int:
        """Load and register all existing custom skills from manifest into tool_registry."""
        if not MANIFEST_FILE.exists() or not self.tool_registry:
            return 0

        count = 0
        try:
            with open(MANIFEST_FILE, "r", encoding="utf-8") as f:
                manifest_data = json.load(f)

            for s in manifest_data.get("skills", []):
                s_name = s.get("name", "")
                s_file = SKILLS_DIR / s.get("file", f"{s_name}.py")
                if s_file.exists():
                    try:
                        raw_code = s_file.read_text(encoding="utf-8", errors="ignore")
                        q_ok, q_msg = self.validate_skill_quality(raw_code, s_name)
                        if not q_ok:
                            logger.warning(f"Skipping invalid/stub custom skill '{s_name}': {q_msg}")
                            continue
                        spec = importlib.util.spec_from_file_location(s_name, str(s_file))
                        if spec and spec.loader:
                            module = importlib.util.module_from_spec(spec)
                            sys.modules[f"custom_skills.{s_name}"] = module
                            spec.loader.exec_module(module)

                            handler = getattr(module, s_name, getattr(module, "run", getattr(module, "execute", None)))
                            if handler and callable(handler):
                                self.tool_registry.register(s_name, self._wrap_skill_handler(handler, s_name))
                                count += 1
                                logger.info(f"Loaded persistent custom skill: {s_name}")
                    except Exception as e:
                        logger.warning(f"Failed to auto-load custom skill '{s_name}': {e}")
        except Exception as e:
            logger.error(f"Error reading custom skills manifest: {e}")

        return count

    def list_skills(self) -> List[Dict[str, Any]]:
        """Return a list of all currently valid saved custom skills."""
        if not MANIFEST_FILE.exists():
            return []
        try:
            with open(MANIFEST_FILE, "r", encoding="utf-8") as f:
                raw_skills = json.load(f).get("skills", [])
            valid_skills: List[Dict[str, Any]] = []
            for s in raw_skills:
                s_name = str(s.get("name") or "")
                s_file = SKILLS_DIR / s.get("file", f"{s_name}.py")
                if s_file.exists():
                    try:
                        q_ok, _q_msg = self.validate_skill_quality(
                            s_file.read_text(encoding="utf-8", errors="ignore"),
                            s_name,
                        )
                        if not q_ok:
                            continue
                    except Exception:
                        continue
                valid_skills.append(s)
            return valid_skills
        except Exception:
            return []

