"""
Local Offline OCR Adapter for CA Bharat AI
Uses Tesseract OCR if installed locally, or native Windows.Media.Ocr (WinRT) on Windows.
Never sends images or documents to external cloud APIs and never silently claims OCR succeeded
when no local OCR backend is functional.
"""

from __future__ import annotations

import json
import os
import platform
import re
import shutil
import subprocess
import tempfile
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from PIL import Image


_WINDOWS_OCR_SCRIPT = r"""
param([string]$ImgPath)
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$asTaskGeneric = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
    $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1'
})[0]
Function Await($WinRtTask, $ResultType) {
    $asTask = $asTaskGeneric.MakeGenericMethod($ResultType)
    $netTask = $asTask.Invoke($null, @($WinRtTask))
    $netTask.Wait(-1) | Out-Null
    $netTask.Result
}
$null = [Windows.Storage.StorageFile, Windows.Storage, ContentType=WindowsRuntime]
$null = [Windows.Graphics.Imaging.BitmapDecoder, Windows.Graphics.Imaging, ContentType=WindowsRuntime]
$null = [Windows.Media.Ocr.OcrEngine, Windows.Media.Ocr, ContentType=WindowsRuntime]
$engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages()
if ($null -eq $engine) {
    $enLang = New-Object Windows.Globalization.Language("en-US")
    if ([Windows.Media.Ocr.OcrEngine]::IsLanguageSupported($enLang)) {
        $engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage($enLang)
    }
}
if ($null -eq $engine) {
    @{ ok = $false; error = "No Windows OCR language pack installed." } | ConvertTo-Json -Compress
    exit 0
}
$file = Await ([Windows.Storage.StorageFile]::GetFileFromPathAsync($ImgPath)) ([Windows.Storage.StorageFile])
$stream = Await ($file.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
$decoder = Await ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
$bitmap = Await ($decoder.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
$res = Await ($engine.RecognizeAsync($bitmap)) ([Windows.Media.Ocr.OcrResult])
$lines = @()
foreach ($ln in $res.Lines) {
    $minX = [double]::MaxValue
    $minY = [double]::MaxValue
    $maxX = 0.0
    $maxY = 0.0
    foreach ($w in $ln.Words) {
        $x0 = [double]$w.BoundingRect.X
        $y0 = [double]$w.BoundingRect.Y
        $x1 = $x0 + [double]$w.BoundingRect.Width
        $y1 = $y0 + [double]$w.BoundingRect.Height
        if ($x0 -lt $minX) { $minX = $x0 }
        if ($y0 -lt $minY) { $minY = $y0 }
        if ($x1 -gt $maxX) { $maxX = $x1 }
        if ($y1 -gt $maxY) { $maxY = $y1 }
    }
    if ($minX -eq [double]::MaxValue) { $minX = 0.0; $minY = 0.0 }
    $lines += @{
        text = $ln.Text
        bbox = @([Math]::Round($minX, 2), [Math]::Round($minY, 2), [Math]::Round($maxX, 2), [Math]::Round($maxY, 2))
    }
}
$stream.Dispose()
@{
    ok = $true
    text = $res.Text
    angle = $res.TextAngle
    lines = $lines
} | ConvertTo-Json -Depth 5 -Compress
"""

_CACHED_PS_SCRIPT_PATH: Optional[str] = None


def _get_windows_ocr_ps_path() -> str:
    global _CACHED_PS_SCRIPT_PATH
    if _CACHED_PS_SCRIPT_PATH and os.path.exists(_CACHED_PS_SCRIPT_PATH):
        return _CACHED_PS_SCRIPT_PATH
    ps_dir = Path(tempfile.gettempdir()) / "ca_bharat_ocr"
    ps_dir.mkdir(parents=True, exist_ok=True)
    ps_path = ps_dir / "win_ocr_runner.ps1"
    ps_path.write_text(_WINDOWS_OCR_SCRIPT, encoding="utf-8")
    _CACHED_PS_SCRIPT_PATH = str(ps_path)
    return _CACHED_PS_SCRIPT_PATH


def find_tesseract_executable() -> Optional[str]:
    found = shutil.which("tesseract")
    if found and os.path.exists(found):
        return found
    for candidate in (
        r"C:\Program Files\Tesseract-OCR\tesseract.exe",
        r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
        os.path.expanduser(r"~\AppData\Local\Programs\Tesseract-OCR\tesseract.exe"),
        "/usr/bin/tesseract",
        "/usr/local/bin/tesseract",
    ):
        if os.path.exists(candidate):
            return candidate
    return None


@lru_cache(maxsize=1)
def _probe_windows_ocr_langs() -> Tuple[bool, List[str]]:
    if platform.system().lower() != "windows":
        return False, []
    try:
        cmd = [
            "powershell",
            "-NoProfile",
            "-Command",
            "Add-Type -AssemblyName System.Runtime.WindowsRuntime; "
            "$null = [Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType=WindowsRuntime]; "
            "([Windows.Media.Ocr.OcrEngine]::AvailableRecognizerLanguages | ForEach-Object { $_.LanguageTag }) | ConvertTo-Json -Compress",
        ]
        out = subprocess.check_output(cmd, text=True, timeout=15).strip()
        if not out:
            return False, []
        parsed = json.loads(out)
        langs = parsed if isinstance(parsed, list) else [str(parsed)]
        langs = [str(x) for x in langs if x]
        return len(langs) > 0, langs
    except Exception:
        return False, []


def get_ocr_status() -> Dict[str, Any]:
    tess_path = find_tesseract_executable()
    tess_ok = False
    if tess_path:
        try:
            import pytesseract  # noqa: F401
            tess_ok = True
        except ImportError:
            tess_ok = False

    win_ok, win_langs = _probe_windows_ocr_langs()
    if tess_ok:
        active = "TESSERACT"
    elif win_ok:
        active = "WINDOWS_MEDIA_OCR"
    else:
        active = "NONE"

    return {
        "available": active != "NONE",
        "active_engine": active,
        "tesseract_installed": tess_ok,
        "tesseract_path": tess_path if tess_ok else None,
        "windows_ocr_available": win_ok,
        "windows_ocr_languages": win_langs,
    }


def _score_ocr_readability(text: str) -> int:
    """Heuristic score preferring real English words & financial numbers over rotated gibberish."""
    alpha_words = re.findall(r"[A-Za-z]{3,}", text or "")
    digits = re.findall(r"\d+", text or "")
    tax_hits = sum(
        1
        for kw in ("form", "pan", "tan", "tax", "salary", "bank", "interest", "date", "amount", "balance", "total", "tds")
        if kw in (text or "").lower()
    )
    return len(alpha_words) * 2 + len(digits) + tax_hits * 10


def _run_tesseract_on_image(img_path: str, tess_path: str) -> Dict[str, Any]:
    import pytesseract

    pytesseract.pytesseract.tesseract_cmd = tess_path
    with Image.open(img_path) as im:
        data = pytesseract.image_to_data(im, output_type=pytesseract.Output.DICT)
        lines_map: Dict[Tuple[int, int, int], List[Tuple[str, float, float, float, float]]] = {}
        n = len(data.get("text", []))
        for idx in range(n):
            word = (data["text"][idx] or "").strip()
            if not word:
                continue
            key = (
                int(data.get("block_num", [0])[idx]),
                int(data.get("par_num", [0])[idx]),
                int(data.get("line_num", [0])[idx]),
            )
            x0 = float(data["left"][idx])
            y0 = float(data["top"][idx])
            x1 = x0 + float(data["width"][idx])
            y1 = y0 + float(data["height"][idx])
            lines_map.setdefault(key, []).append((word, x0, y0, x1, y1))

        lines: List[Dict[str, Any]] = []
        for _, words in sorted(lines_map.items()):
            line_txt = " ".join(w[0] for w in words)
            bbox = [
                round(min(w[1] for w in words), 2),
                round(min(w[2] for w in words), 2),
                round(max(w[3] for w in words), 2),
                round(max(w[4] for w in words), 2),
            ]
            lines.append({"text": line_txt, "bbox": bbox})
        full_text = "\n".join(ln["text"] for ln in lines).strip()
        return {"ok": bool(full_text), "engine": "OCR_TESSERACT", "text": full_text, "lines": lines}


def _run_windows_ocr_on_image(img_path: str) -> Dict[str, Any]:
    ps_path = _get_windows_ocr_ps_path()
    abs_img = str(Path(img_path).resolve())
    out = subprocess.check_output(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", ps_path, "-ImgPath", abs_img],
        text=True,
        timeout=30,
    ).strip()
    if not out:
        return {"ok": False, "engine": "OCR_WINDOWS_MEDIA", "text": "", "lines": [], "error": "Empty OCR response."}
    payload = json.loads(out)
    if not payload.get("ok"):
        return {
            "ok": False,
            "engine": "OCR_WINDOWS_MEDIA",
            "text": "",
            "lines": [],
            "error": payload.get("error") or "Windows OCR engine returned failure.",
        }
    lines = payload.get("lines") or []
    if isinstance(lines, dict):
        lines = [lines]
    full_text = "\n".join(str(ln.get("text") or "").strip() for ln in lines if ln.get("text"))
    return {
        "ok": bool(full_text.strip()),
        "engine": "OCR_WINDOWS_MEDIA",
        "text": full_text or str(payload.get("text") or ""),
        "lines": [
            {
                "text": str(ln.get("text") or "").strip(),
                "bbox": [float(v) for v in (ln.get("bbox") or [0.0, 0.0, 0.0, 0.0])[:4]],
            }
            for ln in lines
            if str(ln.get("text") or "").strip()
        ],
    }


def _invoke_single_pass_ocr(img_path: str, status: Dict[str, Any]) -> Dict[str, Any]:
    if status["active_engine"] == "TESSERACT" and status["tesseract_path"]:
        return _run_tesseract_on_image(img_path, status["tesseract_path"])
    if status["active_engine"] == "WINDOWS_MEDIA_OCR":
        return _run_windows_ocr_on_image(img_path)
    return {
        "ok": False,
        "engine": "NONE",
        "text": "",
        "lines": [],
        "error": "No local OCR backend installed (install Tesseract or enable Windows.Media.Ocr).",
    }


def ocr_image_file(image_path: str, check_rotations: bool = True) -> Dict[str, Any]:
    """
    Runs local OCR on an image file. If initial orientation looks garbled/empty and
    check_rotations=True, tests 90/180/270-degree rotations to recover rotated scans.
    """
    status = get_ocr_status()
    if not status["available"]:
        return {
            "ok": False,
            "engine": "UNAVAILABLE",
            "text": "",
            "lines": [],
            "rotation_applied": 0,
            "error": "Local OCR engine unavailable (Tesseract binary missing and Windows.Media.Ocr unavailable).",
        }

    try:
        best = _invoke_single_pass_ocr(image_path, status)
        best["rotation_applied"] = 0
        best_score = _score_ocr_readability(best.get("text") or "")

        # Only test rotations if upright pass looks very sparse/unreadable
        if check_rotations and best_score < 20:
            with Image.open(image_path) as base_im:
                for angle in (90, 270, 180):
                    rotated = base_im.rotate(angle, expand=True)
                    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tf:
                        rot_path = tf.name
                    try:
                        rotated.save(rot_path, format="PNG")
                        cand = _invoke_single_pass_ocr(rot_path, status)
                        cand_score = _score_ocr_readability(cand.get("text") or "")
                        if cand_score > best_score and len((cand.get("text") or "").strip()) >= 15:
                            best = cand
                            best["rotation_applied"] = angle
                            best_score = cand_score
                    finally:
                        if os.path.exists(rot_path):
                            os.unlink(rot_path)

        return best
    except Exception as exc:
        return {
            "ok": False,
            "engine": status["active_engine"],
            "text": "",
            "lines": [],
            "rotation_applied": 0,
            "error": f"Local OCR execution error: {exc}",
        }


def ocr_pdf_pages(pdf_doc: Any, page_indices: Optional[List[int]] = None, dpi: int = 200) -> Dict[str, Any]:
    """
    Renders specified (or all) PDF pages to PNG and runs local OCR, scaling pixel bounding boxes
    back into PDF points (`px * 72 / dpi`).
    """
    status = get_ocr_status()
    if not status["available"]:
        return {
            "ok": False,
            "engine": "UNAVAILABLE",
            "pages": [],
            "error": "Local OCR engine unavailable (Tesseract binary missing and Windows.Media.Ocr unavailable).",
        }

    indices = page_indices if page_indices is not None else list(range(len(pdf_doc)))
    scale = 72.0 / float(dpi)
    out_pages: List[Dict[str, Any]] = []

    for idx in indices:
        if idx < 0 or idx >= len(pdf_doc):
            continue
        page = pdf_doc[idx]
        pix = page.get_pixmap(dpi=dpi)
        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tf:
            tmp_png = tf.name
        try:
            pix.save(tmp_png)
            res = ocr_image_file(tmp_png, check_rotations=True)
            scaled_lines = []
            for ln in res.get("lines") or []:
                bx = ln.get("bbox") or [0.0, 0.0, 0.0, 0.0]
                scaled_lines.append(
                    {
                        "text": ln["text"],
                        "bbox": [round(float(v) * scale, 2) for v in bx[:4]],
                    }
                )
            out_pages.append(
                {
                    "page_number": idx + 1,
                    "ok": bool(res.get("ok") and (res.get("text") or "").strip()),
                    "engine": res.get("engine"),
                    "text": res.get("text") or "",
                    "lines": scaled_lines,
                    "rotation_applied": res.get("rotation_applied", 0),
                    "error": res.get("error"),
                }
            )
        finally:
            if os.path.exists(tmp_png):
                os.unlink(tmp_png)

    any_ok = any(p["ok"] for p in out_pages)
    return {
        "ok": any_ok,
        "engine": out_pages[0]["engine"] if out_pages else status["active_engine"],
        "pages": out_pages,
        "error": None if any_ok else "Local OCR did not detect readable text on rendered PDF pages.",
    }
