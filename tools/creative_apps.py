"""
TaliGent-NextGen — Native Programmatic Creative App Control (Zero-Mouse).
Provides reliable Windows-native programmatic bridges for:
1. Adobe Photoshop: Windows COM (`Photoshop.Application`) + UTF-8 ExtendScript (.jsx)
2. Blender: Headless `blender --background --python` + live localhost TCP `bpy` bridge generator
3. Adobe Premiere Pro: FCP7 XML (`xmeml v4`) multi-track timeline generator, gzipped `.prproj` inspector,
   UTF-8 `.srt` subtitle writer, and ExtendScript (.jsx) automation script generator.
"""

from __future__ import annotations

import asyncio
import gzip
import json
import logging
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Dict, List, Optional
from xml.dom import minidom

logger = logging.getLogger("CreativeApps")
_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000) if sys.platform == "win32" else 0


def _run_cmd(args: List[str], timeout: int = 120) -> subprocess.CompletedProcess:
    return subprocess.run(
        args,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        creationflags=_NO_WINDOW,
    )


def _is_proc_running(substr: str) -> bool:
    if sys.platform != "win32":
        return False
    try:
        p = _run_cmd(["tasklist", "/FO", "CSV", "/NH"], timeout=10)
        return any(substr.lower() in ln.lower() for ln in (p.stdout or "").splitlines())
    except Exception:
        return False


def _resolve_workspace_file(raw: str, must_exist: bool = False) -> Path:
    from core.capabilities import capabilities
    p = Path(str(raw or "").strip().strip('"').strip("'"))
    if not p.is_absolute() and getattr(capabilities, "workspace_root", None):
        p = Path(capabilities.workspace_root) / p
    p = p.resolve()
    if must_exist and not p.exists():
        raise FileNotFoundError(f"File not found: {p}")
    return p


def _js_str(val: str) -> str:
    return json.dumps(str(val or ""), ensure_ascii=False)


# ---------------------------------------------------------------------------
# 1. ADOBE PHOTOSHOP (Windows COM + ExtendScript JSX)
# ---------------------------------------------------------------------------
def _discover_photoshop() -> List[str]:
    found: List[str] = []
    adobe_root = Path(r"C:\Program Files\Adobe")
    if adobe_root.exists():
        for d in sorted(adobe_root.glob("Adobe Photoshop*"), reverse=True):
            exe = d / "Photoshop.exe"
            if exe.is_file():
                found.append(str(exe))
    return found


def _ps_exec_jsx(jsx_code: str, timeout: int = 90) -> Dict[str, Any]:
    if sys.platform != "win32":
        return {"ok": False, "error": "Photoshop COM automation is supported on Windows."}
    with tempfile.NamedTemporaryFile("w", suffix=".jsx", delete=False, encoding="utf-8") as tf:
        tf.write(jsx_code)
        jsx_path = tf.name
    ps_script = (
        "$ErrorActionPreference = 'Stop'; "
        f"$jsx = Get-Content -Raw -Encoding UTF8 '{jsx_path.replace(chr(39), chr(39)*2)}'; "
        "$ps = New-Object -ComObject Photoshop.Application; "
        "$res = $ps.DoJavaScript($jsx); "
        "if ($null -ne $res) { Write-Output ([string]$res) }"
    )
    try:
        proc = _run_cmd(["powershell", "-NoProfile", "-NonInteractive", "-Command", ps_script], timeout=timeout)
        if proc.returncode != 0:
            return {"ok": False, "error": f"Photoshop COM/JSX failed: {(proc.stderr or proc.stdout).strip()[:1200]}"}
        return {"ok": True, "output": (proc.stdout or "").strip()}
    finally:
        try:
            os.remove(jsx_path)
        except OSError:
            pass


def _photoshop_control(action: str = "status", **kwargs: Any) -> Dict[str, Any]:
    act = str(action or "status").strip().lower()
    if act == "status":
        exes = _discover_photoshop()
        running = _is_proc_running("photoshop.exe")
        return {
            "ok": True,
            "app": "photoshop",
            "installed_executables": exes,
            "running": running,
            "com_available": bool(exes) and sys.platform == "win32",
            "output": f"Photoshop: installed={len(exes) > 0} ({exes[:2]}), running={running}",
        }
    if act == "launch":
        exes = _discover_photoshop()
        if not exes:
            return {"ok": False, "error": "Adobe Photoshop.exe not found in C:\\Program Files\\Adobe."}
        cmd = [exes[0]]
        fp = str(kwargs.get("file_path") or "").strip()
        if fp:
            cmd.append(str(_resolve_workspace_file(fp, must_exist=True)))
        subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return {"ok": True, "executable": exes[0], "output": f"Launched Photoshop: {exes[0]}"}
    if act == "run_jsx":
        jsx = str(kwargs.get("script") or kwargs.get("jsx") or "").strip()
        if not jsx and kwargs.get("script_path"):
            jsx = _resolve_workspace_file(str(kwargs["script_path"]), must_exist=True).read_text(encoding="utf-8")
        if not jsx:
            return {"ok": False, "error": "Provide 'script' (ExtendScript JSX code) or 'script_path'."}
        return _ps_exec_jsx(jsx)
    if act == "inspect_doc":
        jsx = """
(function(){
  if (!app.documents.length) return '{"has_doc":false}';
  var d = app.activeDocument;
  var layers = [];
  for (var i = 0; i < d.layers.length; i++) {
    var l = d.layers[i];
    layers.push('{"name":' + '"' + String(l.name).replace(/"/g,'\\"') + '"' + ',"kind":"' + String(l.kind) + '","visible":' + (l.visible?'true':'false') + ',"opacity":' + Math.round(l.opacity) + '}');
  }
  return '{"has_doc":true,"name":"' + String(d.name).replace(/"/g,'\\"') + '","width":' + d.width.as('px') + ',"height":' + d.height.as('px') + ',"resolution":' + d.resolution + ',"layers":[' + layers.join(',') + ']}';
})();
"""
        return _ps_exec_jsx(jsx)
    if act == "create_doc":
        w = max(64, int(kwargs.get("width") or 1920))
        h = max(64, int(kwargs.get("height") or 1080))
        res = int(kwargs.get("resolution") or 72)
        name = _js_str(kwargs.get("name") or "TaliGent_Canvas")
        jsx = f"app.preferences.rulerUnits = Units.PIXELS; app.documents.add({w}, {h}, {res}, {name}, NewDocumentMode.RGB); 'created ' + {w} + 'x' + {h};"
        return _ps_exec_jsx(jsx)
    if act == "open_file":
        fp = _resolve_workspace_file(str(kwargs.get("file_path") or ""), must_exist=True)
        return _ps_exec_jsx(f"app.open(new File({_js_str(fp.as_posix())})); app.activeDocument.name;")
    if act == "add_text_layer":
        txt = _js_str(kwargs.get("text") or "Title")
        x = int(kwargs.get("x") or 100)
        y = int(kwargs.get("y") or 150)
        size = int(kwargs.get("font_size") or 64)
        color_hex = str(kwargs.get("color") or "FFFFFF").lstrip("#")
        r = int(color_hex[0:2], 16) if len(color_hex) == 6 else 255
        g = int(color_hex[2:4], 16) if len(color_hex) == 6 else 255
        b = int(color_hex[4:6], 16) if len(color_hex) == 6 else 255
        jsx = f"""
app.preferences.rulerUnits = Units.PIXELS;
var d = app.activeDocument;
var ly = d.artLayers.add();
ly.kind = LayerKind.TEXT;
ly.textItem.contents = {txt};
ly.textItem.size = {size};
ly.textItem.position = [{x}, {y}];
var c = new SolidColor(); c.rgb.red={r}; c.rgb.green={g}; c.rgb.blue={b};
ly.textItem.color = c;
'added_text_layer:' + ly.name;
"""
        return _ps_exec_jsx(jsx)
    if act == "place_image":
        fp = _resolve_workspace_file(str(kwargs.get("image_path") or kwargs.get("file_path") or ""), must_exist=True)
        jsx = f"""
var desc = new ActionDescriptor();
desc.putPath(charIDToTypeID('null'), new File({_js_str(fp.as_posix())}));
desc.putEnumerated(charIDToTypeID('FTcs'), charIDToTypeID('QCSt'), charIDToTypeID('Qcsa'));
executeAction(charIDToTypeID('Plc '), desc, DialogModes.NO);
'placed:' + app.activeDocument.activeLayer.name;
"""
        return _ps_exec_jsx(jsx)
    if act == "modify_layer":
        lname = _js_str(kwargs.get("layer_name") or "")
        vis = kwargs.get("visible")
        op = kwargs.get("opacity")
        updates = []
        if vis is not None:
            updates.append(f"l.visible = {'true' if bool(vis) else 'false'};")
        if op is not None:
            updates.append(f"l.opacity = {max(0, min(100, float(op)))};")
        jsx = f"""
var d = app.activeDocument;
var target = {lname};
var l = target ? d.layers.getByName(target) : d.activeLayer;
{' '.join(updates)}
'modified:' + l.name;
"""
        return _ps_exec_jsx(jsx)
    if act == "export":
        out_fp = _resolve_workspace_file(str(kwargs.get("output_path") or "outputs/photoshop_export.png"))
        out_fp.parent.mkdir(parents=True, exist_ok=True)
        fmt = out_fp.suffix.lower().lstrip(".") or "png"
        if fmt == "psd":
            jsx = f"app.activeDocument.saveAs(new File({_js_str(out_fp.as_posix())}), new PhotoshopSaveOptions(), true); 'saved_psd';"
        elif fmt in ("jpg", "jpeg"):
            jsx = f"var o = new JPEGSaveOptions(); o.quality = 10; app.activeDocument.saveAs(new File({_js_str(out_fp.as_posix())}), o, true); 'saved_jpg';"
        else:
            jsx = f"var o = new PNGSaveOptions(); app.activeDocument.saveAs(new File({_js_str(out_fp.as_posix())}), o, true); 'saved_png';"
        res = _ps_exec_jsx(jsx)
        if res.get("ok"):
            res["output_path"] = str(out_fp)
        return res
    return {"ok": False, "error": f"Unknown Photoshop action '{action}'. Use status, launch, inspect_doc, create_doc, open_file, add_text_layer, place_image, modify_layer, export, run_jsx."}


# ---------------------------------------------------------------------------
# 2. BLENDER (Headless `bpy` + Live TCP Bridge)
# ---------------------------------------------------------------------------
def _discover_blender(explicit_path: str = "") -> List[str]:
    found: List[str] = []
    if explicit_path and os.path.isfile(explicit_path):
        found.append(explicit_path)
    wp = shutil.which("blender")
    if wp and wp not in found:
        found.append(wp)
    bf_root = Path(r"C:\Program Files\Blender Foundation")
    if bf_root.exists():
        for d in sorted(bf_root.glob("Blender*"), reverse=True):
            exe = d / "blender.exe"
            if exe.is_file() and str(exe) not in found:
                found.append(str(exe))
    return found


def _ping_blender_live(host: str = "127.0.0.1", port: int = 9876, payload: Optional[Dict[str, Any]] = None) -> Optional[Dict[str, Any]]:
    try:
        with socket.create_connection((host, port), timeout=1.5) as sock:
            sock.settimeout(30.0)
            msg = json.dumps(payload or {"action": "ping"}) + "\n"
            sock.sendall(msg.encode("utf-8"))
            data = sock.recv(65536).decode("utf-8", errors="replace").strip()
            return json.loads(data) if data else {"ok": True}
    except Exception:
        return None


def _run_blender_bpy(script_body: str, blend_path: str = "", blender_path: str = "", timeout: int = 240) -> Dict[str, Any]:
    # Try live viewport bridge first if running
    live = _ping_blender_live(payload={"action": "exec", "code": script_body})
    if live is not None:
        return {"ok": bool(live.get("ok", True)), "mode": "live_bridge", "output": json.dumps(live, ensure_ascii=False)}

    exes = _discover_blender(blender_path)
    if not exes:
        return {"ok": False, "error": "blender.exe not found in PATH or C:\\Program Files\\Blender Foundation."}

    with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False, encoding="utf-8") as tf:
        tf.write(script_body)
        py_path = tf.name
    try:
        cmd = [exes[0], "--background"]
        if blend_path:
            cmd.append(str(_resolve_workspace_file(blend_path, must_exist=True)))
        cmd.extend(["--python", py_path])
        proc = _run_cmd(cmd, timeout=timeout)
        stdout = proc.stdout or ""
        marker_res = None
        for ln in stdout.splitlines():
            if "TALIGENT_BPY_RESULT:" in ln:
                marker_res = ln.split("TALIGENT_BPY_RESULT:", 1)[1].strip()
        if proc.returncode != 0:
            return {"ok": False, "exit_code": proc.returncode, "error": (proc.stderr or stdout)[-1200:]}
        return {"ok": True, "mode": "headless", "output": marker_res or stdout[-2500:]}
    finally:
        try:
            os.remove(py_path)
        except OSError:
            pass


_BLENDER_LIVE_BRIDGE_CODE = '''"""
TaliGent-NextGen Live Blender TCP Bridge (localhost:9876).
Run inside Blender Scripting tab or: blender --python taligent_blender_bridge.py
"""
import bpy
import json
import queue
import socket
import threading

_QUEUE = queue.Queue()
_HOST, _PORT = "127.0.0.1", 9876


def _process_queue():
    while not _QUEUE.empty():
        code, resp_holder, done = _QUEUE.get()
        try:
            ns = {"bpy": bpy}
            exec(code, ns, ns)
            resp_holder["ok"] = True
            resp_holder["result"] = str(ns.get("RESULT", "ok"))
        except Exception as exc:
            resp_holder["ok"] = False
            resp_holder["error"] = str(exc)
        finally:
            done.set()
    return 0.1


def _server_loop():
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind((_HOST, _PORT))
    srv.listen(5)
    while True:
        conn, _ = srv.accept()
        try:
            raw = conn.recv(65536).decode("utf-8", errors="replace").strip()
            req = json.loads(raw) if raw else {}
            if req.get("action") == "ping":
                conn.sendall((json.dumps({"ok": True, "version": bpy.app.version_string}) + "\\n").encode("utf-8"))
                continue
            code = str(req.get("code") or "")
            holder = {}
            ev = threading.Event()
            _QUEUE.put((code, holder, ev))
            ev.wait(timeout=30.0)
            conn.sendall((json.dumps(holder or {"ok": False, "error": "timeout"}) + "\\n").encode("utf-8"))
        except Exception as exc:
            try:
                conn.sendall((json.dumps({"ok": False, "error": str(exc)}) + "\\n").encode("utf-8"))
            except Exception:
                pass
        finally:
            conn.close()


bpy.app.timers.register(_process_queue, persistent=True)
threading.Thread(target=_server_loop, daemon=True).start()
print(f"[TaliGent] Blender Live Bridge listening on {_HOST}:{_PORT}")
'''


def _blender_control(action: str = "status", **kwargs: Any) -> Dict[str, Any]:
    act = str(action or "status").strip().lower()
    if act == "status":
        exes = _discover_blender(str(kwargs.get("blender_path") or ""))
        live = _ping_blender_live()
        running = _is_proc_running("blender.exe")
        return {
            "ok": True,
            "app": "blender",
            "installed_executables": exes,
            "running": running,
            "live_bridge": live is not None,
            "output": f"Blender: installed={len(exes) > 0} ({exes[:2]}), running={running}, live_bridge={live is not None}",
        }
    if act == "launch":
        exes = _discover_blender(str(kwargs.get("blender_path") or ""))
        if not exes:
            return {"ok": False, "error": "blender.exe not found."}
        cmd = [exes[0]]
        fp = str(kwargs.get("blend_path") or kwargs.get("file_path") or "").strip()
        if fp:
            cmd.append(str(_resolve_workspace_file(fp, must_exist=True)))
        subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return {"ok": True, "executable": exes[0], "output": f"Launched Blender: {exes[0]}"}
    if act == "install_live_bridge":
        out_fp = _resolve_workspace_file(str(kwargs.get("output_path") or "outputs/taligent_blender_bridge.py"))
        out_fp.parent.mkdir(parents=True, exist_ok=True)
        out_fp.write_text(_BLENDER_LIVE_BRIDGE_CODE, encoding="utf-8")
        return {
            "ok": True,
            "bridge_script": str(out_fp),
            "output": f"Blender Live TCP Bridge written to [{out_fp.name}](file:///{out_fp.as_posix()}). Run it via Blender Scripting tab or `blender --python \"{out_fp}\"`.",
        }
    if act == "inspect_scene":
        code = (
            "import bpy, json\n"
            "info = {'scene': bpy.context.scene.name, 'fps': bpy.context.scene.render.fps, "
            "'frame_start': bpy.context.scene.frame_start, 'frame_end': bpy.context.scene.frame_end, "
            "'objects': [{'name': o.name, 'type': o.type, 'location': [round(x,3) for x in o.location]} for o in bpy.data.objects]}\n"
            "print('TALIGENT_BPY_RESULT:' + json.dumps(info))\n"
            "RESULT = info\n"
        )
        return _run_blender_bpy(code, blend_path=str(kwargs.get("blend_path") or ""), blender_path=str(kwargs.get("blender_path") or ""))
    if act == "create_scene":
        out_blend = _resolve_workspace_file(str(kwargs.get("output_path") or "outputs/taligent_scene.blend"))
        out_blend.parent.mkdir(parents=True, exist_ok=True)
        obj_type = str(kwargs.get("object_type") or "sphere").lower()
        code = f"""
import bpy, json
bpy.ops.wm.read_factory_settings(use_empty=True)
if {json.dumps(obj_type)} == 'cube':
    bpy.ops.mesh.primitive_cube_add(location=(0,0,1))
elif {json.dumps(obj_type)} == 'monkey':
    bpy.ops.mesh.primitive_monkey_add(location=(0,0,1))
else:
    bpy.ops.mesh.primitive_uv_sphere_add(location=(0,0,1))
hero = bpy.context.active_object
mat = bpy.data.materials.new('HeroMat')
mat.use_nodes = True
bsdf = mat.node_tree.nodes.get('Principled BSDF')
if bsdf: bsdf.inputs['Base Color'].default_value = (0.12, 0.52, 0.92, 1.0)
hero.data.materials.append(mat)
bpy.ops.mesh.primitive_plane_add(size=16, location=(0,0,0))
bpy.ops.object.light_add(type='AREA', location=(4,-4,5))
bpy.context.active_object.data.energy = 600
bpy.ops.object.light_add(type='AREA', location=(-4,3,3))
bpy.context.active_object.data.energy = 250
bpy.ops.object.camera_add(location=(5,-6,3.2), rotation=(1.12,0,0.68))
bpy.context.scene.camera = bpy.context.active_object
bpy.ops.wm.save_as_mainfile(filepath={json.dumps(out_blend.as_posix())})
print('TALIGENT_BPY_RESULT:' + json.dumps({{'saved': {json.dumps(out_blend.as_posix())}}}))
"""
        res = _run_blender_bpy(code, blender_path=str(kwargs.get("blender_path") or ""))
        if res.get("ok"):
            res["output_path"] = str(out_blend)
        return res
    if act == "render":
        blend_p = str(kwargs.get("blend_path") or "")
        out_fp = _resolve_workspace_file(str(kwargs.get("output_path") or "outputs/blender_render.png"))
        out_fp.parent.mkdir(parents=True, exist_ok=True)
        w, h = int(kwargs.get("width") or 1280), int(kwargs.get("height") or 720)
        engine = str(kwargs.get("engine") or "BLENDER_EEVEE_NEXT").upper()
        code = f"""
import bpy, json
sc = bpy.context.scene
sc.render.resolution_x = {w}
sc.render.resolution_y = {h}
sc.render.filepath = {json.dumps(out_fp.as_posix())}
try:
    sc.render.engine = {json.dumps(engine)}
except Exception:
    sc.render.engine = 'BLENDER_EEVEE'
bpy.ops.render.render(write_still=True)
print('TALIGENT_BPY_RESULT:' + json.dumps({{'rendered': {json.dumps(out_fp.as_posix())}}}))
"""
        res = _run_blender_bpy(code, blend_path=blend_p, blender_path=str(kwargs.get("blender_path") or ""), timeout=300)
        if res.get("ok"):
            res["output_path"] = str(out_fp)
        return res
    if act == "export":
        blend_p = str(kwargs.get("blend_path") or "")
        out_fp = _resolve_workspace_file(str(kwargs.get("output_path") or "outputs/blender_export.glb"))
        out_fp.parent.mkdir(parents=True, exist_ok=True)
        ext = out_fp.suffix.lower()
        if ext in (".glb", ".gltf"):
            exp_op = f"bpy.ops.export_scene.gltf(filepath={json.dumps(out_fp.as_posix())})"
        elif ext == ".fbx":
            exp_op = f"bpy.ops.export_scene.fbx(filepath={json.dumps(out_fp.as_posix())})"
        elif ext == ".obj":
            exp_op = f"bpy.ops.wm.obj_export(filepath={json.dumps(out_fp.as_posix())})"
        else:
            return {"ok": False, "error": f"Unsupported export format '{ext}'. Use .glb, .gltf, .fbx, or .obj."}
        code = f"import bpy, json\n{exp_op}\nprint('TALIGENT_BPY_RESULT:' + json.dumps({{'exported': {json.dumps(out_fp.as_posix())}}}))\n"
        res = _run_blender_bpy(code, blend_path=blend_p, blender_path=str(kwargs.get("blender_path") or ""))
        if res.get("ok"):
            res["output_path"] = str(out_fp)
        return res
    if act == "run_bpy":
        code = str(kwargs.get("script") or kwargs.get("code") or "").strip()
        if not code and kwargs.get("script_path"):
            code = _resolve_workspace_file(str(kwargs["script_path"]), must_exist=True).read_text(encoding="utf-8")
        if not code:
            return {"ok": False, "error": "Provide 'script' (Python bpy code) or 'script_path'."}
        return _run_blender_bpy(code, blend_path=str(kwargs.get("blend_path") or ""), blender_path=str(kwargs.get("blender_path") or ""))
    return {"ok": False, "error": f"Unknown Blender action '{action}'. Use status, launch, inspect_scene, create_scene, render, export, run_bpy, install_live_bridge."}


# ---------------------------------------------------------------------------
# 3. ADOBE PREMIERE PRO (FCP7 XML Timeline + .prproj Inspector + JSX + SRT)
# ---------------------------------------------------------------------------
def _discover_premiere() -> List[str]:
    found: List[str] = []
    adobe_root = Path(r"C:\Program Files\Adobe")
    if adobe_root.exists():
        for d in sorted(adobe_root.glob("Adobe Premiere Pro*"), reverse=True):
            exe = d / "Adobe Premiere Pro.exe"
            if exe.is_file():
                found.append(str(exe))
    return found


def _build_fcp7_xml(
    sequence_name: str,
    video_clips: List[str],
    audio_clips: Optional[List[str]] = None,
    markers: Optional[List[Dict[str, Any]]] = None,
    width: int = 1920,
    height: int = 1080,
    fps: int = 30,
    output_path: str = "",
) -> Dict[str, Any]:
    """Generate a standards-compliant Premiere Pro FCP7 XML (xmeml v4) multi-track sequence."""
    from tools.media_studio import probe_media

    fps_i = max(15, min(60, int(fps or 30)))
    tw = max(320, int(width or 1920))
    th = max(240, int(height or 1080))
    out_fp = _resolve_workspace_file(output_path or f"outputs/{re.sub(r'[^A-Za-z0-9_-]+', '_', sequence_name)}.xml")
    out_fp.parent.mkdir(parents=True, exist_ok=True)

    root = ET.Element("xmeml", version="4")
    seq = ET.SubElement(root, "sequence")
    ET.SubElement(seq, "name").text = sequence_name
    rate = ET.SubElement(seq, "rate")
    ET.SubElement(rate, "timebase").text = str(fps_i)
    ET.SubElement(rate, "ntsc").text = "FALSE"

    media = ET.SubElement(seq, "media")
    video = ET.SubElement(media, "video")
    v_fmt = ET.SubElement(video, "format")
    sc = ET.SubElement(v_fmt, "samplecharacteristics")
    sc_r = ET.SubElement(sc, "rate")
    ET.SubElement(sc_r, "timebase").text = str(fps_i)
    ET.SubElement(sc_r, "ntsc").text = "FALSE"
    ET.SubElement(sc, "width").text = str(tw)
    ET.SubElement(sc, "height").text = str(th)
    v_track = ET.SubElement(video, "track")

    timeline_frame = 0
    for idx, raw_clip in enumerate(video_clips, 1):
        clip_fp = _resolve_workspace_file(raw_clip, must_exist=True)
        meta = probe_media(str(clip_fp))
        dur_frames = max(1, int(round(float(meta.get("duration") or 1.0) * fps_i)))
        ci = ET.SubElement(v_track, "clipitem", id=f"vclip-{idx}")
        ET.SubElement(ci, "name").text = clip_fp.name
        ET.SubElement(ci, "duration").text = str(dur_frames)
        cr = ET.SubElement(ci, "rate")
        ET.SubElement(cr, "timebase").text = str(fps_i)
        ET.SubElement(cr, "ntsc").text = "FALSE"
        ET.SubElement(ci, "start").text = str(timeline_frame)
        ET.SubElement(ci, "end").text = str(timeline_frame + dur_frames)
        ET.SubElement(ci, "in").text = "0"
        ET.SubElement(ci, "out").text = str(dur_frames)
        fe = ET.SubElement(ci, "file", id=f"vfile-{idx}")
        ET.SubElement(fe, "name").text = clip_fp.name
        ET.SubElement(fe, "pathurl").text = clip_fp.as_uri()
        fr = ET.SubElement(fe, "rate")
        ET.SubElement(fr, "timebase").text = str(fps_i)
        ET.SubElement(fr, "ntsc").text = "FALSE"
        ET.SubElement(fe, "duration").text = str(dur_frames)
        timeline_frame += dur_frames

    ET.SubElement(seq, "duration").text = str(timeline_frame)

    if audio_clips:
        audio = ET.SubElement(media, "audio")
        a_track = ET.SubElement(audio, "track")
        a_cursor = 0
        for idx, raw_aud in enumerate(audio_clips, 1):
            afp = _resolve_workspace_file(raw_aud, must_exist=True)
            ameta = probe_media(str(afp))
            adur_frames = max(1, int(round(float(ameta.get("duration") or 1.0) * fps_i)))
            ci = ET.SubElement(a_track, "clipitem", id=f"aclip-{idx}")
            ET.SubElement(ci, "name").text = afp.name
            ET.SubElement(ci, "duration").text = str(adur_frames)
            ET.SubElement(ci, "start").text = str(a_cursor)
            ET.SubElement(ci, "end").text = str(a_cursor + adur_frames)
            ET.SubElement(ci, "in").text = "0"
            ET.SubElement(ci, "out").text = str(adur_frames)
            fe = ET.SubElement(ci, "file", id=f"afile-{idx}")
            ET.SubElement(fe, "name").text = afp.name
            ET.SubElement(fe, "pathurl").text = afp.as_uri()
            a_cursor += adur_frames

    for mk in (markers or []):
        if isinstance(mk, dict):
            m_el = ET.SubElement(seq, "marker")
            ET.SubElement(m_el, "name").text = str(mk.get("name") or "Marker")
            ET.SubElement(m_el, "comment").text = str(mk.get("comment") or "")
            mf = int(round(float(mk.get("time_sec") or 0.0) * fps_i))
            ET.SubElement(m_el, "in").text = str(mf)
            ET.SubElement(m_el, "out").text = "-1"

    pretty = minidom.parseString(ET.tostring(root, encoding="utf-8")).toprettyxml(indent="  ", encoding="utf-8").decode("utf-8")
    out_fp.write_text(pretty, encoding="utf-8")
    return {
        "ok": True,
        "output_path": str(out_fp),
        "sequence_name": sequence_name,
        "video_clips": len(video_clips),
        "audio_clips": len(audio_clips or []),
        "total_duration_sec": round(timeline_frame / fps_i, 2),
        "output": f"Generated Premiere Pro FCP7 XML timeline ({len(video_clips)} video, {len(audio_clips or [])} audio, {timeline_frame / fps_i:.2f}s) -> [{out_fp.name}](file:///{out_fp.as_posix()})",
    }


def _inspect_prproj(project_path: str) -> Dict[str, Any]:
    fp = _resolve_workspace_file(project_path, must_exist=True)
    raw = fp.read_bytes()
    try:
        xml_txt = gzip.decompress(raw).decode("utf-8", errors="replace")
    except Exception:
        xml_txt = raw.decode("utf-8", errors="replace")
    # Extract referenced media file paths cleanly
    paths = sorted(set(re.findall(r"<FilePath>([^<]+)</FilePath>", xml_txt)))
    missing = [p for p in paths if not os.path.exists(p)]
    sequences = sorted(set(re.findall(r"<Sequence[^>]*>.*?<Name>([^<]+)</Name>", xml_txt, re.DOTALL)))[:25]
    return {
        "ok": True,
        "project_path": str(fp),
        "media_count": len(paths),
        "missing_media": missing[:30],
        "sequences": sequences,
        "output": f"Inspected `{fp.name}`: {len(paths)} media refs ({len(missing)} offline/missing), {len(sequences)} sequence(s).",
    }


def _premiere_control(action: str = "status", **kwargs: Any) -> Dict[str, Any]:
    act = str(action or "status").strip().lower()
    if act == "status":
        exes = _discover_premiere()
        running = _is_proc_running("adobe premiere pro.exe")
        return {
            "ok": True,
            "app": "premiere",
            "installed_executables": exes,
            "running": running,
            "output": f"Premiere Pro: installed={len(exes) > 0} ({exes[:2]}), running={running}",
        }
    if act == "launch":
        exes = _discover_premiere()
        if not exes:
            return {"ok": False, "error": "Adobe Premiere Pro.exe not found in C:\\Program Files\\Adobe."}
        cmd = [exes[0]]
        fp = str(kwargs.get("project_path") or kwargs.get("file_path") or "").strip()
        if fp:
            cmd.append(str(_resolve_workspace_file(fp, must_exist=True)))
        subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return {"ok": True, "executable": exes[0], "output": f"Launched Premiere Pro: {exes[0]}"}
    if act == "inspect_project":
        fp = str(kwargs.get("project_path") or kwargs.get("file_path") or "").strip()
        if not fp:
            return {"ok": False, "error": "Missing 'project_path' (.prproj)."}
        return _inspect_prproj(fp)
    if act == "build_timeline_xml":
        vclips = kwargs.get("video_clips") or kwargs.get("inputs") or []
        if not isinstance(vclips, list) or not vclips:
            return {"ok": False, "error": "Provide non-empty 'video_clips' list."}
        return _build_fcp7_xml(
            sequence_name=str(kwargs.get("sequence_name") or "TaliGent_Sequence"),
            video_clips=vclips,
            audio_clips=kwargs.get("audio_clips"),
            markers=kwargs.get("markers"),
            width=int(kwargs.get("width") or 1920),
            height=int(kwargs.get("height") or 1080),
            fps=int(kwargs.get("fps") or 30),
            output_path=str(kwargs.get("output_path") or ""),
        )
    if act == "export_srt":
        captions = kwargs.get("captions") or []
        if not isinstance(captions, list) or not captions:
            return {"ok": False, "error": "Provide 'captions' list: [{start, end, text}]."}
        out_fp = _resolve_workspace_file(str(kwargs.get("output_path") or "outputs/premiere_subtitles.srt"))
        out_fp.parent.mkdir(parents=True, exist_ok=True)
        def _srt_ts(s: float) -> str:
            ms = int(round(max(0.0, float(s)) * 1000))
            hh, rem = divmod(ms, 3600000)
            mm, rem = divmod(rem, 60000)
            ss, ms = divmod(rem, 1000)
            return f"{hh:02d}:{mm:02d}:{ss:02d},{ms:03d}"
        lines: List[str] = []
        for idx, c in enumerate(captions, 1):
            lines.append(f"{idx}\n{_srt_ts(c.get('start', 0))} --> {_srt_ts(c.get('end', 2))}\n{str(c.get('text') or '').strip()}\n")
        out_fp.write_text("\n".join(lines), encoding="utf-8")
        return {"ok": True, "output_path": str(out_fp), "output": f"Exported SRT -> [{out_fp.name}](file:///{out_fp.as_posix()})"}
    if act == "generate_jsx":
        media_list = kwargs.get("video_clips") or kwargs.get("inputs") or []
        seq_name = str(kwargs.get("sequence_name") or "TaliGent_Sequence")
        out_fp = _resolve_workspace_file(str(kwargs.get("output_path") or "outputs/premiere_import.jsx"))
        out_fp.parent.mkdir(parents=True, exist_ok=True)
        abs_list = [str(_resolve_workspace_file(x)) for x in media_list]
        jsx = f"""// TaliGent-NextGen Premiere Pro ExtendScript Automation
var files = {json.dumps(abs_list, ensure_ascii=False)};
if (files.length > 0 && app.project) {{
  app.project.importFiles(files, true, app.project.rootItem, false);
  app.project.createNewSequence({json.dumps(seq_name, ensure_ascii=False)}, "taligent-" + Date.now());
}}
"""
        out_fp.write_text(jsx, encoding="utf-8")
        return {"ok": True, "output_path": str(out_fp), "output": f"Generated Premiere ExtendScript -> [{out_fp.name}](file:///{out_fp.as_posix()})"}
    return {"ok": False, "error": f"Unknown Premiere action '{action}'. Use status, launch, inspect_project, build_timeline_xml, export_srt, generate_jsx."}


def _run_creative_app_control_sync(app: str = "", action: str = "status", **kwargs: Any) -> Dict[str, Any]:
    app_low = str(app or "").strip().lower()
    if app_low in ("photoshop", "ps", "adobe_photoshop"):
        return _photoshop_control(action=action, **kwargs)
    if app_low in ("blender", "bpy", "3d"):
        return _blender_control(action=action, **kwargs)
    if app_low in ("premiere", "premiere_pro", "pr", "adobe_premiere"):
        return _premiere_control(action=action, **kwargs)
    return {"ok": False, "error": f"Unsupported creative app '{app}'. Use 'photoshop', 'premiere', or 'blender'."}


async def run_creative_app_control(app: str = "", action: str = "status", **kwargs: Any) -> Dict[str, Any]:
    """Async entrypoint for native zero-mouse control of Photoshop, Premiere Pro & Blender."""
    try:
        return await asyncio.to_thread(_run_creative_app_control_sync, app, action, **kwargs)
    except Exception as exc:
        return {"ok": False, "error": f"Creative app control error ({app}/{action}): {exc}"}
