"""Preflight checks for video production pipeline.

Import and call before each batch operation to catch errors early.

Usage:
    from rainbow_cat_pipeline.pipeline import (
        check_prompts, check_images, ask_build_config, validate_video,
        build_scene_prompt,
    )
"""

import json
import os
import numpy as np
from PIL import Image, ImageStat


# ============================================================
# Checkpoint 1 — Prompt validation
# ============================================================

def check_prompts(scenes, build_prompt_fn, max_chars=2500):
    """Validate all prompts BEFORE calling the API.

    Args:
        scenes: list of scene dicts from script JSON
        build_prompt_fn: function that takes a scene dict and returns a prompt string
        max_chars: API character limit (Kling = 2500)

    Returns:
        True if all valid, False otherwise (prints errors)
    """
    print("=" * 50)
    print("[Checkpoint 1] Prompt validation")
    print("=" * 50)

    all_ok = True
    for scene in scenes:
        sid = scene["id"]
        try:
            prompt = build_prompt_fn(scene)
        except NameError as e:
            print(f"  Scene {sid:02d}: NAME ERROR — {e}")
            print(f"    -> Check for undefined variables in build_prompt()")
            all_ok = False
            continue
        except Exception as e:
            print(f"  Scene {sid:02d}: ERROR — {e}")
            all_ok = False
            continue

        n = len(prompt)
        status = "OK" if n <= max_chars else "TOO LONG"
        marker = "" if n <= max_chars else f"  <<< CUT {n - max_chars} chars"
        print(f"  Scene {sid:02d}: {n:4d}/{max_chars} chars [{status}]{marker}")
        if n > max_chars:
            all_ok = False

    if all_ok:
        print("  => ALL VALID, safe to generate\n")
    else:
        print("  => FIX ERRORS before running batch generation!\n")
    return all_ok


# ============================================================
# Checkpoint 2 — Image quality check + auto-normalize
# ============================================================

def check_images(scenes, img_dir, norm_dir=None, auto_fix=True):
    """Analyze brightness of all generated scene images.

    Args:
        scenes: list of scene dicts
        img_dir: path to directory with scene_XX.png files
        norm_dir: if provided, save normalized copies here
        auto_fix: if True, normalize all to median brightness

    Returns:
        dict of {scene_id: {path, brightness, img, norm_path, factor}}
    """
    print("=" * 50)
    print("[Checkpoint 2] Image brightness check")
    print("=" * 50)

    data = {}
    for scene in scenes:
        sid = scene["id"]
        path = os.path.join(img_dir, f"scene_{sid:02d}.png")
        if not os.path.exists(path):
            print(f"  Scene {sid:02d}: MISSING — {path}")
            continue
        img = Image.open(path).convert("RGB")
        gray = img.convert("L")
        stat = ImageStat.Stat(gray)
        data[sid] = {"path": path, "brightness": stat.mean[0], "img": img}

    if not data:
        print("  No images found!\n")
        return {}

    values = [d["brightness"] for d in data.values()]
    median_b = float(np.median(values))
    min_b, max_b = min(values), max(values)
    spread_pct = (max_b - min_b) / median_b * 100 if median_b > 0 else 0

    print(f"  Range: {min_b:.1f} - {max_b:.1f} (median={median_b:.1f}, spread={spread_pct:.0f}%)")

    anomalies = []
    for sid, d in data.items():
        b = d["brightness"]
        delta_pct = abs(b - median_b) / median_b * 100
        flag = ""
        if delta_pct > 10:
            flag = " <<< ANOMALY"
            anomalies.append(sid)
        print(f"  Scene {sid:02d}: {b:6.1f}  (delta {b - median_b:+.1f}, {delta_pct:.0f}% from median){flag}")

    if spread_pct > 15:
        print(f"  => WARNING: brightness spread {spread_pct:.0f}% exceeds 15%, normalization recommended")

    if auto_fix and norm_dir and anomalies:
        print(f"\n  Auto-normalizing to median {median_b:.1f}...")
        os.makedirs(norm_dir, exist_ok=True)
        for sid, d in data.items():
            b = d["brightness"]
            factor = median_b / max(b, 1.0)
            factor = max(0.7, min(1.3, factor))
            out_path = os.path.join(norm_dir, f"scene_{sid:02d}.png")

            if abs(factor - 1.0) < 0.02:
                d["img"].save(out_path)
            else:
                arr = np.array(d["img"], dtype=np.float32)
                arr = np.clip(arr * factor, 0, 255).astype(np.uint8)
                Image.fromarray(arr).save(out_path)

            d["norm_path"] = out_path
            d["factor"] = factor
            print(f"  Scene {sid:02d}: factor={factor:.3f} -> {os.path.basename(out_path)}")
    else:
        for sid, d in data.items():
            d["norm_path"] = d["path"]
            d["factor"] = 1.0

    print()
    return data


# ============================================================
# Checkpoint 3 — Build configuration confirmation
# ============================================================

BUILD_DEFAULTS = {
    "transition": "coverleft",
    "transition_dur": 0.5,
    "silent_scene_pct": 0.5,
    "silent_scene_max": 2.0,
    "font_name": "",
    "font_size": 56,
    "font_color": "&HFF8FBFFF",
    "outline_color": "&H00FFE4D0FF",
    "outline_width": 3.0,
}

def ask_build_config(script_title="", overrides=None):
    """Show build configuration and return finalized settings.

    Args:
        script_title: episode title for display
        overrides: dict of values to override defaults

    Returns:
        dict of final build config
    """
    config = dict(BUILD_DEFAULTS)
    if overrides:
        config.update(overrides)

    print("=" * 50)
    print(f"[Checkpoint 3] Build Configuration{f' — {script_title}' if script_title else ''}")
    print("=" * 50)

    print(f"""
  Transitions:
    Type:     {config['transition']}
    Duration: {config['transition_dur']}s

  Silent scenes (no dialogue):
    Duration: {config['silent_scene_pct']*100:.0f}% of scripted, max {config['silent_scene_max']}s

  Subtitles:
    Font:     {config['font_name'] or '(system default)'} {config['font_size']}px
    Color:    {config['font_color']}
    Outline:  {config['outline_color']} width={config['outline_width']}
""")
    print("  (Set overrides in build script to change defaults)\n")
    return config


# ============================================================
# Post-mortem: validate final video
# ============================================================

def validate_video(output_path):
    """Quick sanity check on final video file."""
    print("=" * 50)
    print("[Post-build] Video validation")
    print("=" * 50)

    if not os.path.exists(output_path):
        print(f"  MISSING: {output_path}")
        return False

    size_mb = os.path.getsize(output_path) / (1024 * 1024)
    if size_mb < 1:
        print(f"  WARNING: Size only {size_mb:.1f} MB — possibly empty or corrupted")
        return False

    dur_str = "unknown"
    try:
        import subprocess
        result = subprocess.run([
            "ffprobe", "-v", "quiet", "-print_format", "json",
            "-show_format", output_path
        ], capture_output=True, text=True)
        if result.returncode == 0:
            info = json.loads(result.stdout)
            dur_sec = float(info["format"]["duration"])
            dur_str = f"{dur_sec:.1f}s"
    except Exception:
        pass

    print(f"  Size: {size_mb:.1f} MB, Duration: {dur_str}")
    print(f"  Path: {output_path}")
    print(f"  => OK\n")
    return True


# ============================================================
# Prompt builder — reusable across episodes
# ============================================================

def build_scene_prompt(scene, episode_config, style_3d, char_human, char_cat):
    """Assemble a Kling API prompt for a single scene.

    Args:
        scene: dict from 脚本.json (must have id, visual, form)
        episode_config: dict with bg_light and cinematic per scene
        style_3d: global style suffix string
        char_human: human character description
        char_cat: cat character description

    Returns:
        Full prompt string
    """
    sid = scene["id"]
    visual = scene.get("visual", "")
    is_cat = scene.get("form") == "猫"
    char_desc = char_cat if is_cat else char_human
    bg = episode_config.get("bg_light", {}).get(sid, "")
    cinematic = episode_config.get("cinematic", {}).get(sid, "")
    return f"{visual} {char_desc} {bg} {cinematic} {style_3d}"
