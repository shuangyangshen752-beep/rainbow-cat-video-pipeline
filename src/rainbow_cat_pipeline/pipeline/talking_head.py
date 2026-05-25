"""Generate talking-head video segments via P-Video-Avatar.

Integrates with belt CLI to submit, poll, download, and validate talking-head clips.
Callable as a standalone script or imported as a module.

Usage:
  # CLI
  python -m rainbow_cat_pipeline.pipeline.talking_head --episode "D:\\...\\Episode" --scenes 1

  # Module
  from rainbow_cat_pipeline.pipeline import generate_talking_head
  result = generate_talking_head("ref.png", "audio.wav", "output.mp4")
"""

import json
import os
import subprocess
import sys
import time
import tempfile
import shutil
import argparse
import re


def generate_talking_head(ref_image_path, audio_path, output_path,
                          video_prompt="", resolution="1080p", seed=None,
                          belt_exe=None, pvavatar_app="pruna/p-video-avatar",
                          timeout_sec=600, poll_interval=10,
                          max_audio_duration=None,
                          target_w=1080, target_h=1920, target_fps=25):
    """Generate a talking-head video via belt/p-video-avatar.

    Args:
        ref_image_path: Path to reference portrait image.
        audio_path: Path to WAV audio file (GPT-SoVITS output or similar).
        output_path: Where to save the output MP4.
        video_prompt: Optional visual direction for the avatar.
        resolution: "720p" or "1080p".
        seed: Optional random seed for reproducibility.
        belt_exe: Path to belt executable (auto-detects if None).
        pvavatar_app: Belt app ID for the avatar model.
        timeout_sec: Max seconds to wait for belt task completion.
        poll_interval: Seconds between belt task status checks.
        max_audio_duration: If set, trim audio to this many seconds (cost saving).
        target_w, target_h, target_fps: Output normalization targets.

    Returns:
        {"success": bool, "output_path": str, "task_id": str,
         "seed": int, "duration_sec": float, "cost_est": float, "error": str|None}
    """
    result = {"success": False, "output_path": output_path, "task_id": None,
              "seed": None, "duration_sec": 0.0, "cost_est": 0.0, "error": None}

    # Resolve belt path
    if belt_exe is None:
        belt_exe = str(shutil.which("belt") or "")
    if not belt_exe:
        default = os.path.join(os.path.expanduser("~"), "belt", "belt.exe")
        if os.path.exists(default):
            belt_exe = default
    if not belt_exe or not os.path.exists(belt_exe):
        result["error"] = f"belt.exe not found. Install from https://cli.inference.sh"
        return result
    if not os.path.exists(ref_image_path):
        result["error"] = f"Reference image not found: {ref_image_path}"
        return result
    if not os.path.exists(audio_path):
        result["error"] = f"Audio file not found: {audio_path}"
        return result

    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)

    # Get audio duration for cost estimate
    try:
        import soundfile as sf
        audio_dur = sf.info(audio_path).duration
    except Exception:
        audio_dur = 0.0

    # Trim audio if max duration set
    active_audio_path = audio_path
    trimmed_path = None
    if max_audio_duration is not None and audio_dur > max_audio_duration:
        trimmed_path = os.path.join(tempfile.gettempdir(),
                                    f"rainbow_talk_trim_{os.getpid()}.wav")
        trim_result = subprocess.run([
            "ffmpeg", "-y", "-i", audio_path,
            "-t", str(max_audio_duration), "-c", "copy",
            trimmed_path
        ], capture_output=True, text=True, encoding="utf-8", errors="replace")
        if trim_result.returncode == 0 and os.path.getsize(trimmed_path) > 1000:
            active_audio_path = trimmed_path
            audio_dur = max_audio_duration
            print(f"  Audio trimmed to {max_audio_duration:.1f}s for cost saving")

    # Build input JSON
    input_json = {
        "image": ref_image_path,
        "audio": active_audio_path,
        "resolution": resolution,
        "disable_safety_filter": True,
    }
    if video_prompt:
        input_json["video_prompt"] = video_prompt
    if seed is not None:
        input_json["seed"] = seed

    input_tmp = os.path.join(tempfile.gettempdir(), f"rainbow_talk_{os.getpid()}.json")
    with open(input_tmp, "w", encoding="utf-8") as f:
        json.dump(input_json, f, ensure_ascii=False)

    # Submit to belt
    submit_result, submit_err = _submit_belt_task(belt_exe, pvavatar_app, input_tmp)
    try:
        os.unlink(input_tmp)
    except Exception:
        pass
    if trimmed_path:
        try:
            os.unlink(trimmed_path)
        except Exception:
            pass

    if submit_err:
        result["error"] = f"Belt submit failed: {submit_err}"
        return result

    task_id = submit_result
    result["task_id"] = task_id
    print(f"  Task submitted: {task_id}")

    output_data, poll_err = _poll_belt_task(belt_exe, task_id, timeout_sec, poll_interval)
    if poll_err:
        result["error"] = f"Poll failed: {poll_err}"
        return result

    video_url = output_data.get("video", "")
    out_seed = output_data.get("seed", seed)
    if not video_url:
        result["error"] = "No video URL in task output"
        return result

    result["seed"] = out_seed

    if not _download_video(video_url, output_path):
        result["error"] = "Video download failed"
        return result

    print(f"  Downloaded: {os.path.basename(output_path)} ({os.path.getsize(output_path)/1024:.0f} KB)")

    # Validate and normalize
    final_path, norm_err = _validate_and_normalize(
        output_path, target_w, target_h, target_fps)
    if norm_err:
        print(f"  WARNING: validation issue — {norm_err}")
    if final_path != output_path:
        shutil.move(final_path, output_path)

    result["success"] = True
    result["output_path"] = output_path
    result["duration_sec"] = audio_dur
    cost_per_sec = 0.045 if resolution == "1080p" else 0.025
    result["cost_est"] = round(audio_dur * cost_per_sec, 3)
    return result


# ===== Internal helpers =====

def _submit_belt_task(belt_exe, pvavatar_app, input_json_path):
    """Submit to belt app run --no-wait. Returns (task_id, error)."""
    cmd = [belt_exe, "app", "run", pvavatar_app,
           "--function", "run", "--input", input_json_path, "--json", "--no-wait"]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=60)
    except subprocess.TimeoutExpired:
        return None, "belt submit timed out"
    except FileNotFoundError:
        return None, f"belt.exe not found at {belt_exe}"

    output = (proc.stdout or "").strip()
    output_lower = output.lower()

    if any(kw in output_lower for kw in ["insufficient balance", "payment required", "402"]):
        return None, "Insufficient balance. Add credits at https://app.inference.sh/settings/billing"
    if "failed to parse" in output_lower:
        return None, output[-300:]

    try:
        data = json.loads(output)
    except json.JSONDecodeError:
        data = {}

    task_id = data.get("id") or data.get("task_id") or ""
    if task_id:
        return task_id, None
    if data.get("error"):
        return None, str(data["error"])

    m = re.search(r'["\']?id["\']?\s*:\s*["\']([a-zA-Z0-9]+)["\']', output)
    if m:
        return m.group(1), None

    return None, f"Could not parse task_id: {output[:500]}"


def _poll_belt_task(belt_exe, task_id, timeout_sec, poll_interval):
    """Poll belt task get --json. Returns (output_dict, error)."""
    cmd = [belt_exe, "task", "get", task_id, "--json"]
    start = time.time()
    last_status = ""

    while time.time() - start < timeout_sec:
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True,
                                  encoding="utf-8", errors="replace", timeout=30)
        except subprocess.TimeoutExpired:
            time.sleep(poll_interval)
            continue

        output = (proc.stdout or "").strip()
        try:
            data = json.loads(output)
        except json.JSONDecodeError:
            time.sleep(poll_interval)
            continue

        status_text = (data.get("status_text") or data.get("status") or "").lower()
        status_code = data.get("status", None)

        if status_text != last_status:
            print(f"    status={status_text}")
            last_status = status_text

        if status_text in ("completed", "succeeded", "done", "success") or status_code == 10:
            result = data.get("output") or data.get("result") or data.get("data", {})
            if isinstance(result, dict) and result.get("video"):
                return result, None

        elif status_text in ("failed", "error", "cancelled"):
            err_msg = data.get("error") or data.get("message", "unknown failure")
            return None, f"Task {status_text}: {err_msg}"

        time.sleep(poll_interval)

    return None, f"Task {task_id} timed out after {timeout_sec}s"


def _download_video(url, output_path):
    """Download video from URL to local path."""
    try:
        import requests
        resp = requests.get(url, stream=True, timeout=120)
        resp.raise_for_status()
        with open(output_path, "wb") as f:
            for chunk in resp.iter_content(8192):
                f.write(chunk)
        return os.path.getsize(output_path) > 10000
    except Exception as e:
        print(f"    Download error: {e}")
        return False


def _validate_and_normalize(video_path, target_w, target_h, target_fps):
    """Validate video dimensions/framerate. Auto-repair with ffmpeg if needed."""
    try:
        proc = subprocess.run([
            "ffprobe", "-v", "error",
            "-select_streams", "v:0",
            "-show_entries", "stream=width,height,r_frame_rate",
            "-of", "csv=p=0",
            video_path
        ], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30)
        info = proc.stdout.strip()
        if info:
            parts = info.split(",")
            w = int(parts[0])
            h = int(parts[1])
            fps_str = parts[2]
            fps = eval(fps_str) if "/" in fps_str else float(fps_str)
        else:
            return video_path, "ffprobe returned no stream info"
    except Exception as e:
        return video_path, f"ffprobe failed: {e}"

    if w == target_w and h == target_h and abs(fps - target_fps) < 0.1:
        return video_path, None

    print(f"    Normalizing: {w}x{h}@{fps:.1f}fps -> {target_w}x{target_h}@{target_fps}fps")
    temp_path = video_path + ".norm.mp4"
    result = subprocess.run([
        "ffmpeg", "-y",
        "-i", video_path,
        "-vf", (f"scale={target_w}:{target_h}:force_original_aspect_ratio=decrease,"
                f"pad={target_w}:{target_h}:(ow-iw)/2:(oh-ih)/2,"
                f"fps={target_fps},format=yuv420p"),
        "-an",
        "-c:v", "libx264", "-crf", "18", "-preset", "fast",
        temp_path
    ], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)

    if result.returncode != 0:
        return video_path, f"Normalization failed: {(result.stderr or '')[-200:]}"

    return temp_path, None


# ===== CLI =====

def _clamp_scene_list(value):
    """Parse '1,3,9' into [1, 3, 9]."""
    return [int(x.strip()) for x in value.split(",") if x.strip().isdigit()]


def main():
    parser = argparse.ArgumentParser(description="Rainbow Cat Talking Head Generator")
    parser.add_argument("--episode", required=True,
                        help="Episode directory path")
    parser.add_argument("--scenes", type=_clamp_scene_list, default=None,
                        help="Scene IDs to generate (e.g. '1,9'). Default: from script.json")
    parser.add_argument("--ref-image", default=None,
                        help="Reference portrait image path")
    parser.add_argument("--resolution", default="1080p", choices=["720p", "1080p"])
    parser.add_argument("--seed", type=int, default=None)
    args = parser.parse_args()

    episode_dir = os.path.abspath(args.episode)
    script_path = os.path.join(episode_dir, "脚本.json")
    if not os.path.exists(script_path):
        print(f"ERROR: 脚本.json not found in {episode_dir}")
        sys.exit(1)

    # Lazy-load config
    from rainbow_cat_pipeline.config import load_config
    config = load_config(os.path.dirname(episode_dir))

    with open(script_path, "r", encoding="utf-8") as f:
        script = json.load(f)

    scene_ids = args.scenes
    if scene_ids is None:
        scene_ids = script.get("talking_head_scenes", [1])
    if not scene_ids:
        print("No talking head scenes specified.")
        sys.exit(0)

    scene_map = {s["id"]: s for s in script["scenes"]}
    target_scenes = []
    for sid in scene_ids:
        if sid not in scene_map:
            print(f"WARNING: Scene {sid} not found, skipping")
            continue
        s = scene_map[sid]
        if not s.get("dialogue", "").strip():
            print(f"WARNING: Scene {sid} has no dialogue, skipping")
            continue
        target_scenes.append(s)

    if not target_scenes:
        print("No valid talking head scenes to process.")
        sys.exit(0)

    audio_dir = os.path.join(episode_dir, "配音分场景")
    talk_dir = os.path.join(episode_dir, "_talking_head")
    os.makedirs(talk_dir, exist_ok=True)

    # Resolve reference image
    ref_image = args.ref_image
    if ref_image is None:
        for candidate in [
            config.closeup_ref_image_v, config.closeup_ref_image,
            config.default_ref_image_v, config.default_ref_image,
        ]:
            if candidate and os.path.exists(candidate):
                ref_image = candidate
                break
    if not ref_image or not os.path.exists(ref_image):
        print(f"ERROR: Reference image not found. Use --ref-image.")
        sys.exit(1)

    print(f"Episode {script.get('episode', '?')}: {script.get('title', '')}")
    print(f"Talking head scenes: {[s['id'] for s in target_scenes]}")
    print(f"Reference image: {os.path.basename(ref_image)}")
    print(f"Resolution: {args.resolution}")
    print()

    total_cost = 0.0
    import soundfile as sf

    for scene in target_scenes:
        sid = scene["id"]
        audio_path = os.path.join(audio_dir, f"scene_{sid:02d}.wav")
        output_path = os.path.join(talk_dir, f"scene_{sid:02d}_talk.mp4")

        if not os.path.exists(audio_path):
            print(f"Scene {sid:02d}: No WAV audio, skipping")
            continue
        if os.path.exists(output_path):
            print(f"Scene {sid:02d}: Already exists ({os.path.getsize(output_path)/1024:.0f} KB)")
            continue

        video_prompt = scene.get("visual", "").split(".")[0]
        dialogue = scene.get("dialogue", "")[:60]
        print(f"Scene {sid:02d}: \"{dialogue}...\" ({sf.info(audio_path).duration:.1f}s)")

        result = generate_talking_head(
            ref_image_path=ref_image,
            audio_path=audio_path,
            output_path=output_path,
            video_prompt=video_prompt,
            resolution=args.resolution,
            seed=args.seed,
            belt_exe=config.belt.belt_exe,
            pvavatar_app=config.belt.pvavatar_app,
            timeout_sec=config.belt.timeout,
            poll_interval=config.belt.poll_interval,
            max_audio_duration=config.build.talking_head_max_dur,
            target_w=config.video.target_w,
            target_h=config.video.target_h,
            target_fps=config.video.target_fps,
        )

        if result["success"]:
            total_cost += result["cost_est"]
            print(f"  SUCCESS — cost ${result['cost_est']:.3f}, seed={result['seed']}")
        else:
            print(f"  FAILED — {result['error']}")
        print()

    print(f"{'='*50}")
    print(f"Total estimated cost: ${total_cost:.3f}")
    print(f"Output: {talk_dir}")


if __name__ == "__main__":
    main()
