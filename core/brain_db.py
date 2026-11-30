"""
TaliGent-NextGen SQLite Brain (Knowledge & Self-Evolution Store).
Portable single-file SQLite + FTS5 database (`data/taligent_brain.db`) that stores:
- Verified execution playbooks
- Exact tool parameter recipes & common pitfalls
- Error signatures & instant recovery fixes
- Negative constraints (anti-loop & forbidden patterns)
- Dynamic Python skills catalog (loadable directly into ToolRegistry)

Designed for Teacher-Student Knowledge Distillation: populate with a strong
cloud model (e.g. DeepSeek) and drop `taligent_brain.db` into any installation
to upgrade small local models immediately without changing code.
"""

import ast
from contextlib import contextmanager
import importlib.util
import json
import logging
import re
import sqlite3
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from core.paths import get_data_file

logger = logging.getLogger("BrainDB")

SCHEMA_SQL = """
PRAGMA journal_mode=WAL;
PRAGMA synchronous=NORMAL;

CREATE TABLE IF NOT EXISTS playbooks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    domain TEXT NOT NULL,
    intent_pattern TEXT NOT NULL,
    steps_json TEXT NOT NULL,
    verified_count INTEGER NOT NULL DEFAULT 1,
    fail_count INTEGER NOT NULL DEFAULT 0,
    source_model TEXT NOT NULL DEFAULT 'seed',
    updated_at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS tool_recipes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tool_name TEXT NOT NULL,
    scenario TEXT NOT NULL,
    exact_args_json TEXT NOT NULL,
    common_pitfalls TEXT NOT NULL DEFAULT '',
    example_output TEXT NOT NULL DEFAULT '',
    updated_at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS error_solutions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    error_signature TEXT NOT NULL,
    root_cause TEXT NOT NULL,
    fix_action TEXT NOT NULL,
    confidence REAL NOT NULL DEFAULT 0.9,
    updated_at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS negative_constraints (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    topic TEXT NOT NULL,
    forbidden_pattern TEXT NOT NULL,
    reason TEXT NOT NULL,
    alternative_action TEXT NOT NULL,
    updated_at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS skills_catalog (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    description TEXT NOT NULL,
    python_code TEXT NOT NULL,
    args_schema_json TEXT NOT NULL DEFAULT '{}',
    is_enabled INTEGER NOT NULL DEFAULT 1,
    updated_at REAL NOT NULL
);

CREATE VIRTUAL TABLE IF NOT EXISTS brain_fts USING fts5(
    kind,
    ref_id UNINDEXED,
    title,
    body,
    tokenize='unicode61'
);
"""


_STOPWORDS = {
    "في", "من", "على", "الى", "إلى", "عن", "مع", "هذا", "هذه", "التي", "الذي", "ان", "أن",
    "قم", "اريد", "أريد", "المطلوب", "اولا", "أولا", "ثم", "فقط", "جدا", "جداً", "هل", "ما",
    "كيف", "لماذا", "بعد", "قبل", "كل", "اي", "أي", "او", "أو", "لا", "لم", "لن", "كان",
    "the", "and", "for", "with", "this", "that", "from", "into", "your", "please", "want",
    "make", "create", "just", "only", "then", "also", "using", "use", "need", "help",
}

_AR_TO_EN_BRIDGE = {
    "صور": "image t2i i2i comfyui",
    "صوره": "image t2i i2i comfyui",
    "كرتون": "cartoon i2i comfyui image_generation",
    "كرتوني": "cartoon i2i comfyui image_generation",
    "بيكسار": "pixar i2i comfyui image_generation",
    "تعديل": "edit i2i comfyui",
    "تحويل": "convert i2i comfyui",
    "حول": "convert i2i comfyui",
    "كاراكتر": "character_sheet character_design comfyui",
    "شخصيه": "character_sheet character_design",
    "شخصية": "character_sheet character_design",
    "تعابير": "expression_sheet character_design",
    "وجه": "expression_sheet character_design",
    "لوكيشن": "location_sheet world_building",
    "موقع": "location_sheet world_building web",
    "مكان": "location_sheet world_building",
    "خلفيه": "location_sheet world_building",
    "فيديو": "video t2v i2v video_production comfyui",
    "تحريك": "animate i2v video_production comfyui",
    "مشهد": "scene storyboard video_production",
    "لقطه": "shot storyboard video_production",
    "مسلسل": "series_writing storyboard character_design",
    "حلقه": "series_writing script",
    "سيناريو": "series_writing script",
    "قصه": "series_writing script",
    "ستوري": "storyboard keyframe",
    "مونتاج": "advanced_video_montage post_production ffmpeg_studio_tool ffmpeg transitions trim",
    "دمج": "stitch concat post_production advanced_video_montage ffmpeg",
    "صوت": "arabic_tts_dubbing sfx_audio_mixing audio_ducking_and_loudness audio",
    "دبلجه": "arabic_tts_dubbing tts",
    "حوار": "arabic_tts_dubbing lip_sync",
    "شفاه": "lip_sync",
    "مؤثرات": "sfx_audio_mixing sound_design_and_pacing ffmpeg",
    "ترجمه": "subtitles_and_captions audio_mastering_subtitles burn_subtitles subtitles ffmpeg_studio_tool",
    "رياكت": "reactjs vite_jsx",
    "فايت": "vite_jsx reactjs",
    "تايلوند": "tailwindcss vite_jsx",
    "دوكر": "docker compose",
    "حاويه": "docker",
    "اوبونتو": "ubuntu linux",
    "سيرفر": "servers virtual_servers nginx",
    "خادم": "servers virtual_servers",
    "امان": "cybersecurity security",
    "حمايه": "cybersecurity security",
    "ثغره": "cybersecurity security",
    "بايثون": "python",
    "نود": "nodejs javascript",
    "كوتلن": "kotlin android",
    "موبايل": "react_native kotlin",
    "كومفي": "comfyui comfyui_studio_run",
    "فحص": "inspect_workspace_summary verify_project_health",
    "بناء": "verify_project_health build",
    "واتساب": "whatsapp_notify whatsapp_automation",
    "واتس": "whatsapp_notify whatsapp_automation",
    "رساله": "whatsapp_notify whatsapp_automation",
    "ارسل": "whatsapp_notify whatsapp_automation",
    "ابلغني": "whatsapp_notify whatsapp_automation",
    "اشعار": "whatsapp_notify whatsapp_automation",
    "رقم": "whatsapp_notify whatsapp_automation",
    "برومبت": "cinematography_prompting prompt comfyui",
    "كاميرا": "cinematography_prompting video_production",
    "اضاءه": "cinematography_prompting",
    "تايبسكريبت": "typescript_strict",
    "قاعده": "databases_sql sqlite postgres",
    "بيانات": "databases_sql",
    "بوستغريس": "databases_sql",
    "فاست": "fastapi_backend python",
    "نيكست": "nextjs_fullstack reactjs",
    "الكترون": "electron_desktop",
    "اختبار": "automated_testing_and_qa qa_test_runner_tool e2e_ui_and_recorded_testing git_cicd_testing",
    "شهاده": "systemd_reverse_proxy cybersecurity",
    "جدار": "linux_windows_hardening cybersecurity",
    "تشفير": "appsec_auth_jwt cybersecurity",
    "صلاحيات": "appsec_auth_jwt linux_windows_hardening",
    "نسخ": "monitoring_backup_recovery",
    "احتياطي": "monitoring_backup_recovery",
    "خيارات": "interactive_choices",
    "خيار": "interactive_choices",
    "اقتراح": "interactive_choices",
    "رؤيه": "inspect_image view_image",
    "معاينه": "preview launch browser web_app_preview_launch",
    "معاينة": "preview launch browser web_app_preview_launch",
    "اطلع": "inspect_image view_image",
    "ملامح": "inspect_image character_design cinematography_prompting",
    "تطبيق": "nodejs web app frontend backend software_architecture_delivery",
    "واجهة": "frontend html css ui web_app_preview_launch",
    "واجهه": "frontend html css ui web_app_preview_launch",
    "تشغيل": "run start server web_app_preview_launch",
    "شغل": "run start server web_app_preview_launch",
    "برمجه": "software_architecture_delivery code",
    "برمجة": "software_architecture_delivery code",
    "كود": "software_architecture_delivery javascript python",
    "سكربت": "nodejs javascript python script",
    "وورك": "custom_comfyui_workflow workflow_path comfyui",
    "تنظيم": "long_project_organization project_plan",
    "مخطط": "long_project_organization project_plan",
    "اداه": "create_skill self_tooling",
    "اداة": "create_skill self_tooling",
    "مهاره": "create_skill self_tooling",
    "مهارة": "create_skill self_tooling",
    "تسجيل": "screen_recorder_tool screen_recording_walkthrough e2e_ui_and_recorded_testing record gdigrab",
    "سجل": "screen_recorder_tool screen_recording_walkthrough record gdigrab",
    "شاشه": "screen_recorder_tool screen_recording_walkthrough screen_gif_and_documentation desktop gdigrab",
    "التقاط": "screen_recorder_tool take_screenshot screen_recording_walkthrough",
    "جيف": "screen_recorder_tool screen_gif_and_documentation to_gif gif",
    "اخراج": "cinematic_director_tool cinematic_directing_grammar cinematography_prompting multi_camera_and_continuity",
    "مخرج": "cinematic_director_tool cinematic_directing_grammar cinematography_prompting",
    "سينمائي": "cinematic_director_tool cinematic_directing_grammar cinematography_prompting sound_design_and_pacing",
    "سينما": "cinematic_director_tool cinematic_directing_grammar cinematography_prompting",
    "عدسه": "cinematic_directing_grammar cinematography_prompting lens focal",
    "عدسات": "cinematic_directing_grammar cinematography_prompting lens",
    "زاويه": "cinematic_directing_grammar multi_camera_and_continuity camera angle",
    "زوايا": "cinematic_directing_grammar multi_camera_and_continuity camera angles",
    "ايقاع": "sound_design_and_pacing advanced_video_montage pacing",
    "استمراريه": "multi_camera_and_continuity cinematic_directing_grammar continuity",
    "قص": "advanced_video_montage ffmpeg_studio_tool trim cut remove_silence",
    "تقطيع": "advanced_video_montage ffmpeg_studio_tool trim cut",
    "انتقالات": "advanced_video_montage ffmpeg_studio_tool transitions xfade acrossfade",
    "انتقال": "advanced_video_montage ffmpeg_studio_tool transitions xfade",
    "تلوين": "advanced_video_montage ffmpeg_studio_tool speed_grade color_grade lut",
    "تسريع": "advanced_video_montage ffmpeg_studio_tool speed_grade setpts atempo",
    "تبطيء": "advanced_video_montage ffmpeg_studio_tool speed_grade slowmo",
    "صمت": "advanced_video_montage audio_ducking_and_loudness ffmpeg_studio_tool remove_silence",
    "سكتات": "advanced_video_montage ffmpeg_studio_tool remove_silence",
    "مكساج": "audio_ducking_and_loudness sfx_audio_mixing ffmpeg_studio_tool loudnorm ducking",
    "موسيقي": "audio_ducking_and_loudness sfx_audio_mixing bgm_volume sidechain",
    "نصوص": "subtitles_and_captions ffmpeg_studio_tool burn_subtitles srt",
    "عمودي": "vertical_reels_repurposing ffmpeg_studio_tool reframe_vertical 9:16",
    "ريلز": "vertical_reels_repurposing content_creation_pipeline reframe_vertical reels 9:16",
    "شورتس": "vertical_reels_repurposing content_creation_pipeline reframe_vertical shorts 9:16",
    "تيك": "vertical_reels_repurposing content_creation_pipeline tiktok 9:16",
    "تيكتوك": "vertical_reels_repurposing content_creation_pipeline tiktok 9:16",
    "يوتيوب": "content_creation_pipeline thumbnail_and_visual_hook youtube",
    "محتوي": "content_creation_pipeline cinematic_director_tool content_package hook retention",
    "صناعه": "content_creation_pipeline cinematic_director_tool video_production",
    "هوك": "content_creation_pipeline thumbnail_and_visual_hook hook",
    "خطاف": "content_creation_pipeline thumbnail_and_visual_hook hook",
    "مصغره": "thumbnail_and_visual_hook content_creation_pipeline thumbnail",
    "ثامبنيل": "thumbnail_and_visual_hook content_creation_pipeline thumbnail",
    "اختبارات": "automated_testing_and_qa qa_test_runner_tool visual_e2e_inspector_tool e2e_ui_and_recorded_testing media_deliverable_qa",
    "جوده": "automated_testing_and_qa media_deliverable_qa qa_test_runner_tool visual_timeline_audit validate_media",
    "تحقق": "qa_test_runner_tool visual_e2e_inspector_tool verify_project_health media_deliverable_qa validate_media",
    "انتاج": "video_production cinematic_directing_grammar content_creation_pipeline faceless_channel_full_automation advanced_video_montage",
    "تزامن": "jumpcut_talking_head_editing ffmpeg_studio_tool lip_sync remove_silence",
    "سوداء": "dpi_window_and_audio_screen_recording visual_timeline_audit qa_test_runner_tool blackdetect",
    "تجمد": "visual_timeline_audit qa_test_runner_tool freezedetect",
    "تجاوب": "frontend_responsive_and_console_qa visual_e2e_inspector_tool web_e2e_audit responsive",
    "كونسول": "frontend_responsive_and_console_qa visual_e2e_inspector_tool web_e2e_audit",
    "كاريوكي": "kinetic_ass_captions_reels cinematic_director_tool generate_ass_karaoke",
    "متحركه": "kinetic_ass_captions_reels ken_burns_documentary_broll ffmpeg_studio_tool",
    "وثائقي": "ken_burns_documentary_broll faceless_channel_full_automation zoompan",
    "زوم": "ken_burns_documentary_broll ffmpeg_studio_tool zoompan",
    "تقريب": "ken_burns_documentary_broll cinematic_directing_grammar zoompan dolly",
    "مايك": "dpi_window_and_audio_screen_recording screen_recorder_tool dshow audio_device",
    "مايكروفون": "dpi_window_and_audio_screen_recording screen_recorder_tool dshow audio_device",
    "نافذه": "dpi_window_and_audio_screen_recording screen_recorder_tool manage_window",
    "بصري": "visual_timeline_audit visual_e2e_inspector_tool visual_diff video_timeline_sheet",
    "مقارنه": "visual_e2e_inspector_tool visual_diff frontend_responsive_and_console_qa",
    "ميزانسين": "director_blocking_and_eyeline cinematic_directing_grammar blocking",
    "رست": "rust_systems_async cargo rustc tokio axum",
    "راست": "rust_systems_async cargo rustc tokio axum",
    "لارافيل": "laravel_modern_fullstack artisan eloquent php",
    "لارافل": "laravel_modern_fullstack artisan eloquent php",
    "بوتستراب": "bootstrap_css_modern bootstrap data-bs-theme",
    "انيميشن": "web_animation_motion canvas_webgl_threejs_animation programmatic_animation_tool gsap framer",
    "رسوم": "web_animation_motion canvas_webgl_threejs_animation programmatic_animation_tool svg canvas",
    "لينوكس": "linux_os_kernel_systemd ubuntu servers system_server_diag_tool",
    "لينكس": "linux_os_kernel_systemd ubuntu servers system_server_diag_tool",
    "انظمه": "linux_os_kernel_systemd windows_os_internals system_server_diag_tool",
    "سيبراني": "cybersecurity security_audit_tool devsecops_secret_scanning appsec_auth_jwt",
    "ثغرات": "cybersecurity security_audit_tool scan_codebase owasp",
    "اختراق": "cybersecurity security_audit_tool linux_windows_hardening",
    "جيت": "git_advanced_workflows git_cicd_testing system_server_diag_tool git_safety_audit",
    "مستودع": "git_advanced_workflows git_safety_audit git",
    "فرع": "git_advanced_workflows git branch rebase",
    "تعارض": "git_advanced_workflows git merge conflict",
    "vitsjs": "vite_jsx vitejs_rolldown_architecture vite reactjs",
    "vitejs": "vite_jsx vitejs_rolldown_architecture vite reactjs",
    "جافا": "java_21_spring_boot java spring maven gradle",
    "سبرينغ": "java_21_spring_boot java spring",
    "تصميم": "ui_ux_design_systems modern_web_design_architecture ui_ux_design_system_tool",
    "تجربه": "ui_ux_design_systems modern_web_design_architecture ux",
    "تباين": "ui_ux_design_systems ui_ux_design_system_tool audit_contrast wcag",
    "الوان": "ui_ux_design_systems ui_ux_design_system_tool generate_tokens color",
    "بينتو": "modern_web_design_architecture ui_ux_design_system_tool bento",
    "شروحات": "video_tutorials_and_screencasts screen_recorder_tool cinematic_director_tool tutorial_storyboard",
    "شرح": "video_tutorials_and_screencasts screen_recorder_tool tutorial_storyboard",
    "وثائقيات": "documentary_filmmaking_and_montage ken_burns_documentary_broll cinematic_director_tool documentary_script",
    "كوين": "comfyui_qwen_image_editor comfyui_qwen_music_and_audio comfyui_prompt_and_workflow_architect qwen",
    "qwen": "comfyui_qwen_image_editor comfyui_qwen_music_and_audio comfyui_prompt_and_workflow_architect",
    "ltx": "comfyui_ltx_video_mastery comfyui_prompt_and_workflow_architect custom_comfyui_workflow",
    "minimax": "comfyui_minimax_r2v_mastery comfyui_prompt_and_workflow_architect",
    "الحان": "comfyui_qwen_music_and_audio comfyui_prompt_and_workflow_architect music",
    "توزيع": "comfyui_qwen_music_and_audio sfx_audio_mixing music",
}


def _normalize_ar(tok: str) -> str:
    t = tok.lower()
    t = re.sub(r"[أإآ]", "ا", t)
    t = t.replace("ى", "ي").replace("ة", "ه")
    return t


def _sanitize_fts_query(text: str) -> str:
    """Build a safe, bilingual-expanded FTS5 OR query from user goal/error text."""
    tokens = re.findall(r"[\w\u0600-\u06FF]{2,}", text or "")
    seen = set()
    clean: List[str] = []

    def _add(term: str) -> None:
        low = term.lower().strip()
        if len(low) < 2 or low in seen or low in _STOPWORDS:
            return
        seen.add(low)
        clean.append(f'"{low}"*')

    for tok in tokens:
        low = tok.lower()
        norm = _normalize_ar(low)
        if low in _STOPWORDS or norm in _STOPWORDS:
            continue
        _add(low)
        if norm != low:
            _add(norm)
        # Strip common Arabic prefixes (ال / بال / وال / لل) for bridge matching
        stripped = re.sub(r"^(وال|بال|كال|فال|لل|ال)", "", norm)
        for candidate in (norm, stripped):
            if candidate in _AR_TO_EN_BRIDGE:
                for en_tok in _AR_TO_EN_BRIDGE[candidate].split():
                    _add(en_tok)
        if len(clean) >= 18:
            break
    return " OR ".join(clean)


_COMFY_MEDIA_DOMAINS = frozenset({
    "comfyui", "custom_comfyui_workflow", "comfyui_server_lifecycle",
    "comfyui_long_video_pipeline", "comfyui_image_vs_video_separation",
    "comfyui_adaptive_architecture", "comfyui_create_skill_loop",
    "comfyui_ltx_video_mastery", "comfyui_minimax_r2v_mastery",
    "comfyui_qwen_image_editor", "comfyui_qwen_music_and_audio",
    "video_production", "image_generation", "character_design",
    "storyboard", "world_building", "series_writing",
    "cinematography_prompting", "lip_sync", "arabic_tts_dubbing",
    "sfx_audio_mixing", "post_production", "audio_mastering_subtitles",
    "whatsapp_automation",
})

_COMFY_MEDIA_TOOLS = frozenset({
    "comfyui_studio_run", "prepare_comfyui_workflow", "comfyui",
    "comfyui_server_control", "tts_studio_tool", "inspect_image",
    "whatsapp_notify", "comfyui_prompt_and_workflow_architect",
})

_COMFY_MEDIA_SKILLS = frozenset({
    "comfyui_studio_run", "prepare_comfyui_workflow", "tts_studio_tool",
    "comfyui_prompt_and_workflow_architect",
})


def classify_goal_domain(goal: str, has_locked_comfy_wf: bool = False) -> str:
    """Classify goal into 'comfy_media', 'coding_app', or 'general' for strict BrainDB isolation."""
    if has_locked_comfy_wf:
        return "comfy_media"
    g_low = (goal or "").lower()
    if not g_low.strip():
        return "general"

    comfy_neg_cues = (
        "without comfyui", "no comfyui", "not comfyui", "without comfy", "comfyui-free",
        "بدون كومفي", "بدون comfy", "لا تستخدم comfyui", "لا تستخدم كومفي",
    )
    comfy_cues = (
        "comfyui", "comfyui_studio_run", "prepare_comfyui_workflow", "minimax", "ltx", "wan2",
        "qwen image", "qwen_image", "qwen edit", "qwen music", "ace-step", "mmaudio",
        "flux", "lora", "checkpoint", "sdxl", "character_sheet", "expression_sheet",
        "location_sheet", "i2v", "t2v", "i2i", "t2i", "وورك فلو", "الورك فلو", "كومفي",
        "كاراكتر شيت", "تعابير الوجه", "حول صورة", "حوّل صورة", "بيكسار", "كرتوني",
        "تحريك صورة", "ميني ماكس", "ال تي اكس", "كوين",
    )
    if not any(nk in g_low for nk in comfy_neg_cues) and any(k in g_low for k in comfy_cues):
        return "comfy_media"

    coding_cues = (
        "node", "npm", "node:http", "html", "css", "javascript", "typescript", "react",
        "vite", "vitejs", "vitsjs", "next", "nextjs", "jsx", "tailwind", "bootstrap",
        "playwright", "python", "fastapi", "flask", "django", "php", "laravel", "artisan",
        "composer", "rust", "cargo", "rustc", "c++", "cpp", "cmake", "java", "spring",
        "maven", "gradle", "kotlin", "ktor", "ui/ux", "design system", "bento",
        "git", "linux", "ubuntu", "systemd", "sysctl", "cybersecurity", "owasp",
        "gsap", "framer-motion", "three.js", "threejs",
        "docker", "nginx", "sql", "sqlite", "postgres", "web app", "local web app",
        "frontend", "backend", "server.js", "package.json", "mock-apis", "e2e", "endpoint",
        "شغل المشروع", "تشغيل المشروع", "معاينة المشروع", "واجهة المشروع", "تطبيق ويب",
        "مشروع برمجي", "خادم", "واجهة", "برمجة", "كود", "سكربت", "موقع ويب",
        "بناء تطبيق", "بناء مشروع", "ما قمت ببنائه", "لارافيل", "بوتستراب", "رست",
        "لينوكس", "لينكس", "سيبراني", "جيت", "جافا", "كوتلن", "تصميم واجهات",
    )
    if any(k in g_low for k in coding_cues):
        return "coding_app"

    return "general"


class BrainDB:
    """SQLite + FTS5 persistent brain for TaliGent-NextGen."""

    def __init__(self, db_path: Optional[Path] = None) -> None:
        self.db_path = Path(db_path) if db_path else get_data_file("data/taligent_brain.db")
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()
        self._seed_defaults_if_empty()

    @contextmanager
    def _connect(self):
        conn = sqlite3.connect(str(self.db_path), timeout=5.0)
        conn.row_factory = sqlite3.Row
        try:
            with conn:
                yield conn
        finally:
            conn.close()

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(SCHEMA_SQL)

    def _index_fts(self, conn: sqlite3.Connection, kind: str, ref_id: int, title: str, body: str) -> None:
        conn.execute("DELETE FROM brain_fts WHERE kind = ? AND ref_id = ?", (kind, ref_id))
        conn.execute(
            "INSERT INTO brain_fts (kind, ref_id, title, body) VALUES (?, ?, ?, ?)",
            (kind, ref_id, title, body),
        )

    # ------------------------------------------------------------------ Writers
    def add_playbook(
        self,
        domain: str,
        intent_pattern: str,
        steps: List[str],
        source_model: str = "distilled",
        verified_count: int = 1,
    ) -> int:
        now = time.time()
        steps_json = json.dumps(steps, ensure_ascii=False)
        with self._connect() as conn:
            existing = conn.execute(
                "SELECT id, verified_count FROM playbooks WHERE domain = ? AND intent_pattern = ?",
                (domain.strip(), intent_pattern.strip()),
            ).fetchone()
            if existing:
                rid = int(existing["id"])
                conn.execute(
                    "UPDATE playbooks SET steps_json = ?, verified_count = ?, source_model = ?, updated_at = ? WHERE id = ?",
                    (steps_json, int(existing["verified_count"]) + verified_count, source_model, now, rid),
                )
            else:
                cur = conn.execute(
                    "INSERT INTO playbooks (domain, intent_pattern, steps_json, verified_count, source_model, updated_at) VALUES (?, ?, ?, ?, ?, ?)",
                    (domain.strip(), intent_pattern.strip(), steps_json, verified_count, source_model, now),
                )
                rid = int(cur.lastrowid)
            self._index_fts(conn, "playbook", rid, f"{domain} {intent_pattern}", " ".join(steps))
            return rid

    def add_tool_recipe(
        self,
        tool_name: str,
        scenario: str,
        exact_args: Dict[str, Any],
        common_pitfalls: str = "",
        example_output: str = "",
    ) -> int:
        now = time.time()
        args_json = json.dumps(exact_args, ensure_ascii=False)
        with self._connect() as conn:
            existing = conn.execute(
                "SELECT id FROM tool_recipes WHERE tool_name = ? AND scenario = ?",
                (tool_name.strip(), scenario.strip()),
            ).fetchone()
            if existing:
                rid = int(existing["id"])
                conn.execute(
                    "UPDATE tool_recipes SET exact_args_json = ?, common_pitfalls = ?, example_output = ?, updated_at = ? WHERE id = ?",
                    (args_json, common_pitfalls, example_output, now, rid),
                )
            else:
                cur = conn.execute(
                    "INSERT INTO tool_recipes (tool_name, scenario, exact_args_json, common_pitfalls, example_output, updated_at) VALUES (?, ?, ?, ?, ?, ?)",
                    (tool_name.strip(), scenario.strip(), args_json, common_pitfalls, example_output, now),
                )
                rid = int(cur.lastrowid)
            self._index_fts(conn, "recipe", rid, f"{tool_name} {scenario}", f"{args_json} {common_pitfalls}")
            return rid

    def add_error_solution(
        self,
        error_signature: str,
        root_cause: str,
        fix_action: str,
        confidence: float = 0.9,
    ) -> int:
        now = time.time()
        with self._connect() as conn:
            existing = conn.execute(
                "SELECT id FROM error_solutions WHERE error_signature = ?",
                (error_signature.strip(),),
            ).fetchone()
            if existing:
                rid = int(existing["id"])
                conn.execute(
                    "UPDATE error_solutions SET root_cause = ?, fix_action = ?, confidence = ?, updated_at = ? WHERE id = ?",
                    (root_cause, fix_action, float(confidence), now, rid),
                )
            else:
                cur = conn.execute(
                    "INSERT INTO error_solutions (error_signature, root_cause, fix_action, confidence, updated_at) VALUES (?, ?, ?, ?, ?)",
                    (error_signature.strip(), root_cause, fix_action, float(confidence), now),
                )
                rid = int(cur.lastrowid)
            self._index_fts(conn, "error", rid, error_signature, f"{root_cause} {fix_action}")
            return rid

    def add_negative_constraint(
        self,
        topic: str,
        forbidden_pattern: str,
        reason: str,
        alternative_action: str,
    ) -> int:
        now = time.time()
        with self._connect() as conn:
            existing = conn.execute(
                "SELECT id FROM negative_constraints WHERE topic = ? AND forbidden_pattern = ?",
                (topic.strip(), forbidden_pattern.strip()),
            ).fetchone()
            if existing:
                rid = int(existing["id"])
                conn.execute(
                    "UPDATE negative_constraints SET reason = ?, alternative_action = ?, updated_at = ? WHERE id = ?",
                    (reason, alternative_action, now, rid),
                )
            else:
                cur = conn.execute(
                    "INSERT INTO negative_constraints (topic, forbidden_pattern, reason, alternative_action, updated_at) VALUES (?, ?, ?, ?, ?)",
                    (topic.strip(), forbidden_pattern.strip(), reason, alternative_action, now),
                )
                rid = int(cur.lastrowid)
            self._index_fts(conn, "constraint", rid, f"{topic} {forbidden_pattern}", f"{reason} {alternative_action}")
            return rid

    def upsert_skill(
        self,
        name: str,
        description: str,
        python_code: str,
        args_schema: Optional[Dict[str, Any]] = None,
        is_enabled: bool = True,
    ) -> int:
        clean_name = name.strip().lower().replace("-", "_")
        if not clean_name.isidentifier():
            raise ValueError(f"Invalid skill name '{name}'")
        ast.parse(python_code)  # Validate syntax before persisting
        now = time.time()
        schema_json = json.dumps(args_schema or {}, ensure_ascii=False)
        with self._connect() as conn:
            existing = conn.execute("SELECT id FROM skills_catalog WHERE name = ?", (clean_name,)).fetchone()
            if existing:
                rid = int(existing["id"])
                conn.execute(
                    "UPDATE skills_catalog SET description = ?, python_code = ?, args_schema_json = ?, is_enabled = ?, updated_at = ? WHERE id = ?",
                    (description, python_code, schema_json, 1 if is_enabled else 0, now, rid),
                )
            else:
                cur = conn.execute(
                    "INSERT INTO skills_catalog (name, description, python_code, args_schema_json, is_enabled, updated_at) VALUES (?, ?, ?, ?, ?, ?)",
                    (clean_name, description, python_code, schema_json, 1 if is_enabled else 0, now),
                )
                rid = int(cur.lastrowid)
            self._index_fts(conn, "skill", rid, clean_name, description)
            return rid

    # ------------------------------------------------------------------ Queries
    def query_for_goal(
        self,
        goal: str,
        limit: int = 3,
        suppress_minimax: bool = False,
        max_chars: int = 2400,
        domain_hint: str = "",
    ) -> str:
        """Return compact, domain-isolated FTS5-matched playbooks, tool recipes & constraints for a goal."""
        g_low = (goal or "").lower()
        if any(k in g_low for k in ("لا تولد", "لاتولد", "ثبت ذاكرتك", "do not generate", "don't generate", "stop generating")):
            if not any(c in g_low for c in ("بل ولد", "بل أنشئ", "instead generate")):
                return ""
        fts_q = _sanitize_fts_query(goal)
        if not fts_q:
            return ""
        eff_domain = domain_hint or classify_goal_domain(goal, has_locked_comfy_wf=suppress_minimax)
        is_coding_app = (eff_domain == "coding_app")
        allow_ffmpeg = any(
            k in g_low for k in (
                "ffmpeg", "مونتاج", "فيديو", "قص", "انتقال", "دمج", "ترجم", "صوت",
                "شورتس", "ريلز", "تسجيل", "شاش", "video", "montage", "subtitle", "record",
            )
        )
        sections: List[str] = []
        try:
            with self._connect() as conn:
                rows = conn.execute(
                    """
                    SELECT kind, ref_id, bm25(brain_fts) AS rank
                    FROM brain_fts
                    WHERE brain_fts MATCH ?
                    ORDER BY rank
                    LIMIT ?
                    """,
                    (fts_q, max(limit, 1) * 10),
                ).fetchall()

                seen_keys = set()
                deferred_runtime: List[str] = []
                for r in rows:
                    kind = r["kind"]
                    rid = int(r["ref_id"])
                    if (kind, rid) in seen_keys:
                        continue
                    seen_keys.add((kind, rid))

                    if kind == "playbook":
                        pb = conn.execute("SELECT * FROM playbooks WHERE id = ?", (rid,)).fetchone()
                        if pb and int(pb["verified_count"]) >= int(pb["fail_count"]):
                            pb_dom = str(pb["domain"] or "")
                            if is_coding_app and pb_dom in _COMFY_MEDIA_DOMAINS:
                                continue
                            steps = json.loads(pb["steps_json"])
                            steps_txt = " -> ".join(str(s) for s in steps[:5])
                            if suppress_minimax and pb_dom in ("video_production", "comfyui_server_lifecycle") and "minimax" in steps_txt.lower():
                                continue
                            line = f"- [Playbook/{pb_dom}] {pb['intent_pattern']}: {steps_txt}"
                            if pb_dom == "runtime_learned":
                                if not deferred_runtime:
                                    deferred_runtime.append(line)
                            else:
                                sections.append(line)
                    elif kind == "recipe":
                        rc = conn.execute("SELECT * FROM tool_recipes WHERE id = ?", (rid,)).fetchone()
                        if rc:
                            t_name = str(rc["tool_name"] or "")
                            args_s = str(rc["exact_args_json"] or "")
                            pit_s = str(rc["common_pitfalls"] or "")
                            scen_s = str(rc["scenario"] or "")
                            if is_coding_app:
                                if t_name in _COMFY_MEDIA_TOOLS:
                                    continue
                                if t_name == "ffmpeg_studio_tool" and not allow_ffmpeg:
                                    continue
                                if t_name == "project_plan" and any(
                                    k in (args_s + scen_s).lower() for k in ("comfy", "ltx", "ai influencer")
                                ):
                                    continue
                            if suppress_minimax and t_name == "comfyui_studio_run":
                                is_vid_recipe = '"mode": "i2v"' in args_s or '"mode": "t2v"' in args_s
                                if "minimax" in (args_s + " " + pit_s).lower() or (is_vid_recipe and '"workflow_path"' not in args_s):
                                    continue
                            pit = f" | Avoid: {pit_s}" if pit_s else ""
                            sections.append(
                                f"- [ToolRecipe/{t_name}] {scen_s} => args={args_s}{pit}"
                            )
                    elif kind == "constraint":
                        nc = conn.execute("SELECT * FROM negative_constraints WHERE id = ?", (rid,)).fetchone()
                        if nc:
                            if is_coding_app and str(nc["topic"] or "") in _COMFY_MEDIA_DOMAINS:
                                continue
                            sections.append(
                                f"- [Constraint/{nc['topic']}] NEVER: {nc['forbidden_pattern']} -> INSTEAD: {nc['alternative_action']}"
                            )
                    elif kind == "skill":
                        sk = conn.execute("SELECT name, description FROM skills_catalog WHERE id = ? AND is_enabled = 1", (rid,)).fetchone()
                        if sk:
                            sk_name = str(sk["name"] or "")
                            if is_coding_app and (sk_name in _COMFY_MEDIA_SKILLS or (sk_name == "ffmpeg_studio_tool" and not allow_ffmpeg)):
                                continue
                            sections.append(f"- [Skill `{sk_name}`] {sk['description']}")

                    if len(sections) >= limit + 2:
                        break
                if deferred_runtime and len(sections) < limit + 1:
                    sections.extend(deferred_runtime[:1])
        except Exception as e:
            logger.debug(f"BrainDB query_for_goal warning: {e}")
            return ""

        if not sections:
            return ""

        has_comfy_sec = any("comfyui" in s.lower() or "workflow_path" in s.lower() for s in sections)
        if eff_domain == "coding_app":
            grounding_rule = (
                "SQLITE BRAIN GUIDANCE (Software Engineering & Verification):\n"
                "- [RULE] Obey the user's exact stack, port, APIs, and UI spec from `.taligent/project_spec.md` verbatim. "
                "Write complete runnable files with zero `// TODO` stubs, verify syntax/HTTP/tests, and open the live URL with `launch_app` when asked to run or preview.\n"
            )
        elif eff_domain == "comfy_media" or has_comfy_sec:
            grounding_rule = (
                "SQLITE BRAIN GUIDANCE (Verified Skills, Playbooks & Self-Tooling Rules):\n"
                "- [RULE] Use `workflow_path` in `comfyui_studio_run`/`comfyui` ONLY for valid/verified workflows matching the requested modality. "
                "On `missing_node_type`/HTTP 400 or a user MiniMax/built-in override, OMIT `workflow_path` and call built-in `comfyui_studio_run` directly — NEVER use `create_skill` to wrap or patch ComfyUI workflows. "
                "Organize long tasks with `project_plan`, use `create_skill` only for non-ComfyUI automation gaps, and verify paths before acting.\n"
            )
        else:
            grounding_rule = (
                "SQLITE BRAIN GUIDANCE (Verified Skills & Execution Rules):\n"
                "- [RULE] Organize multi-step work with `project_plan`, verify paths and real outputs before claiming done, and strictly follow the user's latest instructions.\n"
            )
        out_lines = [grounding_rule.rstrip("\n")]
        cur_len = len(out_lines[0])
        for sec in sections:
            clean_sec = sec if len(sec) <= 520 else (sec[:517].rstrip() + "...")
            if cur_len + 1 + len(clean_sec) > max_chars:
                if len(out_lines) == 1:
                    rem = max(80, max_chars - cur_len - 5)
                    out_lines.append(clean_sec[:rem].rstrip() + "...")
                break
            out_lines.append(clean_sec)
            cur_len += 1 + len(clean_sec)
        return "\n".join(out_lines)[:max_chars]

    def find_error_fix(self, error_text: str, limit: int = 2) -> str:
        """Look up known fixes for a tool execution error."""
        fts_q = _sanitize_fts_query(error_text)
        if not fts_q:
            return ""
        hints: List[str] = []
        try:
            with self._connect() as conn:
                rows = conn.execute(
                    """
                    SELECT ref_id, bm25(brain_fts) AS rank
                    FROM brain_fts
                    WHERE brain_fts MATCH ? AND kind = 'error'
                    ORDER BY rank
                    LIMIT ?
                    """,
                    (fts_q, limit),
                ).fetchall()
                for r in rows:
                    es = conn.execute("SELECT * FROM error_solutions WHERE id = ?", (int(r["ref_id"]),)).fetchone()
                    if es:
                        hints.append(f"Cause: {es['root_cause']} | Fix: {es['fix_action']}")
        except Exception as e:
            logger.debug(f"BrainDB find_error_fix warning: {e}")
        return " ; ".join(hints)

    _NOISY_GOAL_MARKERS = (
        "خاطئ", "غلط", "مازلت", "لم احصل", "لم أحصل", "زهايمر", "غبي", "تناحة",
        "حيوان", "بهيم", "اوقف", "أوقف", "لماذا", "توقف", "فشل", "مرفوض",
        "wrong", "failed", "still nothing", "stop", "stupid", "idiot", "alzheimer",
    )
    _NOISY_STEP_MARKERS = (
        "failed", "skipped", "blocked", "auto_reviewer", "system_verifier",
        "system_supervisor", "timed out", "error (exit code", "تم إيقاف",
        "تم اكتشاف تكرار", "-> error",
    )
    _TRIVIAL_READ_TOOLS = ("list_dir(", "read_file(", "search_files(", "inspect_image(", "view_image(")

    def record_outcome(self, goal: str, steps: List[str], success: bool, source_model: str = "runtime") -> None:
        """Strict quality-gated learning: only retain clean multi-step non-trivial workflows (max 15 rows)."""
        if not success or not goal or not steps:
            return
        goal_clean = re.sub(r"\s+", " ", goal.strip())
        if len(goal_clean) < 15:
            return
        g_low = goal_clean.lower()
        if any(m in g_low for m in self._NOISY_GOAL_MARKERS):
            return

        # Reject any trajectory that hit errors, skipped loops, or supervisor rejections
        if any(any(nm in str(s).lower() for nm in self._NOISY_STEP_MARKERS) for s in steps):
            return

        compact_steps = [str(s).split("\n")[0][:180].strip() for s in steps[-6:] if str(s).strip()]
        if len(compact_steps) < 2:
            return

        # Reject purely passive read-only inspections so they don't bloat playbooks
        has_action = any(
            not any(triv in st.lower() for triv in self._TRIVIAL_READ_TOOLS)
            for st in compact_steps
        )
        if not has_action:
            return

        try:
            self.add_playbook(
                domain="runtime_learned",
                intent_pattern=goal_clean[:160],
                steps=compact_steps,
                source_model=source_model,
                verified_count=1,
            )
            # Cap runtime_learned at 15 most recent rows
            with self._connect() as conn:
                old_rows = conn.execute(
                    "SELECT id FROM playbooks WHERE domain = 'runtime_learned' ORDER BY updated_at DESC, id DESC LIMIT -1 OFFSET 15"
                ).fetchall()
                if old_rows:
                    ids = [int(r["id"]) for r in old_rows]
                    placeholders = ",".join("?" for _ in ids)
                    conn.execute(f"DELETE FROM playbooks WHERE id IN ({placeholders})", ids)
                    conn.execute(f"DELETE FROM brain_fts WHERE kind = 'playbook' AND ref_id IN ({placeholders})", ids)
        except Exception as e:
            logger.debug(f"BrainDB record_outcome warning: {e}")

    def cleanup_noisy_runtime_playbooks(self, vacuum: bool = True) -> int:
        """Purge polluted/complaint/trivial runtime_learned playbooks, rebuild FTS5, and optionally VACUUM."""
        removed = 0
        try:
            with self._connect() as conn:
                rows = conn.execute(
                    "SELECT id, intent_pattern, steps_json FROM playbooks WHERE domain = 'runtime_learned' ORDER BY updated_at DESC, id DESC"
                ).fetchall()
                del_ids: List[int] = []
                kept = 0
                for r in rows:
                    rid = int(r["id"])
                    intent = str(r["intent_pattern"] or "").strip()
                    i_low = intent.lower()
                    steps_raw = str(r["steps_json"] or "")
                    s_low = steps_raw.lower()
                    is_bad = (
                        len(intent) < 15
                        or any(m in i_low for m in self._NOISY_GOAL_MARKERS)
                        or any(m in s_low for m in self._NOISY_STEP_MARKERS)
                    )
                    if not is_bad:
                        try:
                            st_list = json.loads(steps_raw)
                            has_action = any(
                                not any(triv in str(st).lower() for triv in self._TRIVIAL_READ_TOOLS)
                                for st in (st_list or [])
                            )
                            if len(st_list or []) < 2 or not has_action:
                                is_bad = True
                        except Exception:
                            is_bad = True
                    if is_bad or kept >= 15:
                        del_ids.append(rid)
                    else:
                        kept += 1

                if del_ids:
                    placeholders = ",".join("?" for _ in del_ids)
                    conn.execute(f"DELETE FROM playbooks WHERE id IN ({placeholders})", del_ids)
                    removed = len(del_ids)
                conn.execute("INSERT INTO brain_fts(brain_fts) VALUES('rebuild')")
                conn.commit()
                conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")

            if vacuum:
                vac_conn = sqlite3.connect(str(self.db_path), timeout=5.0, isolation_level=None)
                try:
                    vac_conn.execute("VACUUM")
                finally:
                    vac_conn.close()
        except Exception as e:
            logger.warning(f"BrainDB cleanup_noisy_runtime_playbooks warning: {e}")
        return removed

    def sync_skills_to_registry(self, tool_registry: Any) -> int:
        """Load enabled skills from skills_catalog directly into ToolRegistry."""
        if not tool_registry:
            return 0
        loaded = 0
        try:
            with self._connect() as conn:
                rows = conn.execute(
                    "SELECT name, description, python_code FROM skills_catalog WHERE is_enabled = 1"
                ).fetchall()
            skills_cache_dir = self.db_path.parent / "brain_skills_cache"
            skills_cache_dir.mkdir(parents=True, exist_ok=True)
            for row in rows:
                sname = row["name"]
                if sname in tool_registry.tools:
                    meta_list = getattr(tool_registry, "brain_skills_meta", None)
                    if not isinstance(meta_list, list):
                        meta_list = []
                        tool_registry.brain_skills_meta = meta_list
                    if not any(m.get("name") == sname for m in meta_list):
                        meta_list.append({"name": sname, "description": row["description"] or "BrainDB skill"})
                    continue
                try:
                    mod_file = skills_cache_dir / f"{sname}.py"
                    mod_file.write_text(row["python_code"], encoding="utf-8")
                    spec = importlib.util.spec_from_file_location(f"brain_skill_{sname}", str(mod_file))
                    if spec and spec.loader:
                        module = importlib.util.module_from_spec(spec)
                        sys.modules[f"brain_skills.{sname}"] = module
                        spec.loader.exec_module(module)
                        handler = (
                            getattr(module, sname, None)
                            or getattr(module, "run", None)
                            or getattr(module, "execute", None)
                        )
                        if handler and callable(handler):
                            if not getattr(handler, "__doc__", None) and row["description"]:
                                handler.__doc__ = row["description"]
                            tool_registry.register(sname, handler)
                            meta_list = getattr(tool_registry, "brain_skills_meta", None)
                            if not isinstance(meta_list, list):
                                meta_list = []
                                tool_registry.brain_skills_meta = meta_list
                            meta_list.append({"name": sname, "description": row["description"] or "BrainDB skill"})
                            loaded += 1
                except Exception as se:
                    logger.warning(f"Failed loading BrainDB skill '{sname}': {se}")
        except Exception as e:
            logger.debug(f"BrainDB sync_skills_to_registry warning: {e}")
        return loaded

    def get_stats(self) -> Dict[str, Any]:
        with self._connect() as conn:
            return {
                "db_path": str(self.db_path),
                "playbooks": conn.execute("SELECT COUNT(*) FROM playbooks").fetchone()[0],
                "tool_recipes": conn.execute("SELECT COUNT(*) FROM tool_recipes").fetchone()[0],
                "error_solutions": conn.execute("SELECT COUNT(*) FROM error_solutions").fetchone()[0],
                "negative_constraints": conn.execute("SELECT COUNT(*) FROM negative_constraints").fetchone()[0],
                "skills_catalog": conn.execute("SELECT COUNT(*) FROM skills_catalog").fetchone()[0],
            }

    # ------------------------------------------------------------------ Seeds
    def _seed_defaults_if_empty(self) -> None:
        stats = self.get_stats()
        if stats["playbooks"] > 0 or stats["tool_recipes"] > 0:
            return

        # 1. Tool Recipes (helps small models call TaliGent tools accurately on first try)
        self.add_tool_recipe(
            tool_name="comfyui",
            scenario="Check ComfyUI local server status, GPU/VRAM, and queue on 127.0.0.1:8188",
            exact_args={"action": "status"},
            common_pitfalls="Do NOT open browser or click UI buttons to test ComfyUI.",
        )
        self.add_tool_recipe(
            tool_name="comfyui",
            scenario="List available checkpoints, LoRAs, or models in ComfyUI",
            exact_args={"action": "list_models", "node_type": "checkpoints"},
            common_pitfalls="Check available models before modifying model names in a workflow JSON.",
        )
        self.add_tool_recipe(
            tool_name="comfyui",
            scenario="Run a ComfyUI API-format workflow JSON and save video/image output with clickable link",
            exact_args={"action": "queue_prompt", "workflow_path": "D:/path/to/workflow_api.json", "overrides": {}},
            common_pitfalls="Requires API Format JSON (with class_type keys), NOT UI Format (nodes/links). Always include the returned [filename](file:///...) link in the final response.",
        )
        self.add_tool_recipe(
            tool_name="read_file",
            scenario="Read a large JSON or code file in pages without repeating lines",
            exact_args={"path": "file_path", "start_line": 1, "max_lines": 250},
            common_pitfalls="Never call read_file twice with the same path and start_line=1; pass start_line=N+1 to read further.",
        )
        self.add_tool_recipe(
            tool_name="run_command",
            scenario="Execute PowerShell commands on Windows cleanly",
            exact_args={"command": "cmd1; cmd2"},
            common_pitfalls="PowerShell 5.1 does not support '&&'; always use ';' between commands.",
        )

        # 2. Playbooks
        self.add_playbook(
            domain="comfyui",
            intent_pattern="توليد فيديو أو صورة عبر ComfyUI برمجياً أو فحص الاتصال بكومفي يو اي",
            steps=[
                "1. Call comfyui(action='status') to verify 127.0.0.1:8188 is online.",
                "2. If a workflow JSON path is provided, call read_file ONCE to inspect node IDs and inputs.",
                "3. Call comfyui(action='queue_prompt', workflow_path=..., overrides={...}) to generate & save output to data/comfyui_outputs/.",
                "4. Reply to user with done=true and include the exact clickable [filename](file:///...) link.",
            ],
            source_model="seed",
        )

        # 3. Error Solutions
        self.add_error_solution(
            error_signature="صيغة الواجهة UI Workflow Format وليس API Format",
            root_cause="ComfyUI workflow JSON exported in UI format (contains 'nodes' and 'links' instead of node-ID -> class_type map).",
            fix_action="Ask user to export via Save (API Format) in ComfyUI Dev Mode, or inspect the API-format JSON file instead.",
        )
        self.add_error_solution(
            error_signature="The token '&&' is not a valid statement separator",
            root_cause="Used bash-style && inside Windows PowerShell 5.1.",
            fix_action="Replace '&&' with ';' in run_command.",
        )

        # 4. Negative Constraints
        self.add_negative_constraint(
            topic="comfyui browser",
            forbidden_pattern="Opening browser or clicking ComfyUI web UI when user asks for programmatic ComfyUI generation",
            reason="Slow, fragile, and violates user preference for programmatic API control.",
            alternative_action="Use the dedicated `comfyui` tool directly.",
        )
        self.add_negative_constraint(
            topic="read_file loop",
            forbidden_pattern="Calling read_file repeatedly on the same file with identical start_line",
            reason="Causes infinite loop and wastes context tokens.",
            alternative_action="Use the already-read content or pass start_line=next_line.",
        )


brain_db = BrainDB()
