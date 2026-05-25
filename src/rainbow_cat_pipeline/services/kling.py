"""Kling AI image generation API client.

Handles JWT authentication, image encoding, task submission,
polling, and download. Used by per-episode storyboard scripts.

Usage:
    from rainbow_cat_pipeline.services import KlingClient
    from rainbow_cat_pipeline.config import load_config

    config = load_config("D:\\MyProject")
    client = KlingClient(config.kling)

    # Single image
    task_id = client.create_image("a cat in space", ref_b64=None)
    url = client.poll_task(task_id)
    client.download_image(url, "output.png")

    # Batch
    results = client.generate_batch(scenes, build_prompt_fn, select_ref_fn, output_dir)
"""

import time
import json
import os
import base64

import jwt
import requests


class KlingClient:
    """Client for Kling AI image generation API (kling-v2-1)."""

    def __init__(self, kling_config):
        self.ak = kling_config.access_key
        self.sk = kling_config.secret_key
        self.base_url = kling_config.base_url
        self.model = kling_config.model
        self.n = kling_config.n
        self.aspect_ratio = kling_config.aspect_ratio
        self.image_reference = kling_config.image_reference
        self.image_fidelity = kling_config.image_fidelity
        self.poll_max_wait = kling_config.poll_max_wait
        self.poll_interval = kling_config.poll_interval

    # ===== Authentication =====

    def _make_token(self):
        headers = {"alg": "HS256", "typ": "JWT"}
        payload = {
            "iss": self.ak,
            "exp": int(time.time()) + 1800,
            "nbf": int(time.time()) - 5,
        }
        return jwt.encode(payload, self.sk, headers=headers)

    def _headers(self):
        return {
            "Authorization": f"Bearer {self._make_token()}",
            "Content-Type": "application/json",
        }

    # ===== Image utilities =====

    @staticmethod
    def encode_image(path):
        """Base64-encode an image file. Returns None if path doesn't exist."""
        if not os.path.exists(path):
            return None
        with open(path, "rb") as f:
            return base64.b64encode(f.read()).decode("utf-8")

    # ===== API calls =====

    def create_image(self, prompt, ref_b64=None):
        """Submit an image generation task.

        Args:
            prompt: Text prompt (max 2500 chars for Kling).
            ref_b64: Optional base64-encoded reference image for subject-reference mode.

        Returns:
            task_id string.

        Raises:
            Exception on API error.
        """
        body = {
            "prompt": prompt,
            "model_name": self.model,
            "n": self.n,
            "aspect_ratio": self.aspect_ratio,
        }
        if ref_b64:
            body["image"] = ref_b64
            body["image_reference"] = self.image_reference
            body["image_fidelity"] = self.image_fidelity

        resp = requests.post(
            f"{self.base_url}/v1/images/generations",
            headers=self._headers(),
            json=body,
            timeout=60,
        )
        data = resp.json()
        if data.get("code") != 0:
            raise Exception(f"Kling API error: {data.get('message', data)}")
        return data["data"]["task_id"]

    def poll_task(self, task_id, max_wait=None):
        """Poll until task completes. Returns image URL.

        Args:
            task_id: Task ID from create_image.
            max_wait: Max seconds to wait (default: self.poll_max_wait).

        Returns:
            Image URL string.

        Raises:
            TimeoutError if task doesn't complete in time.
            Exception on task failure.
        """
        if max_wait is None:
            max_wait = self.poll_max_wait

        url = f"{self.base_url}/v1/images/generations/{task_id}"
        start = time.time()

        while time.time() - start < max_wait:
            resp = requests.get(url, headers=self._headers(), timeout=30)
            data = resp.json()
            if data.get("code") != 0:
                time.sleep(self.poll_interval)
                continue

            status = data["data"]["task_status"]
            if status == "succeed":
                return data["data"]["task_result"]["images"][0]["url"]
            elif status == "failed":
                raise Exception(
                    f"Task failed: {data['data'].get('task_status_msg', 'unknown')}"
                )

            time.sleep(self.poll_interval)

        raise TimeoutError(f"Task {task_id} timed out after {max_wait}s")

    def download_image(self, url, filepath):
        """Download an image from URL to local filepath."""
        resp = requests.get(url, stream=True, timeout=60)
        resp.raise_for_status()
        with open(filepath, "wb") as f:
            for chunk in resp.iter_content(8192):
                f.write(chunk)
        size_kb = os.path.getsize(filepath) / 1024
        print(f"    Downloaded: {os.path.basename(filepath)} ({size_kb:.0f} KB)")

    # ===== Batch generation =====

    def generate_batch(self, scenes, build_prompt_fn, select_ref_fn,
                       output_dir, tasks_file=None, skip_existing=True):
        """Submit all scenes in parallel, poll, and download.

        Args:
            scenes: List of scene dicts from script JSON.
            build_prompt_fn: (scene) -> prompt string.
            select_ref_fn: (scene) -> ref_b64 or None.
            output_dir: Directory for output PNGs.
            tasks_file: Optional JSON file to cache task IDs (for resume).
            skip_existing: If True, skip scenes where output PNG already exists.

        Returns:
            Number of successfully generated images.
        """
        os.makedirs(output_dir, exist_ok=True)

        # Load cached tasks for resume
        tasks = {}
        if tasks_file and os.path.exists(tasks_file):
            with open(tasks_file, "r", encoding="utf-8") as f:
                tasks = json.load(f)

        # Phase 1: Identify pending scenes
        pending = {}
        for scene in scenes:
            scene_id = scene["id"]
            fname = f"scene_{scene_id:02d}.png"
            output_path = os.path.join(output_dir, fname)
            sid = str(scene_id)

            if skip_existing and os.path.exists(output_path):
                is_cat = scene.get("form") == "猫"
                form_label = "CAT" if is_cat else "HUMAN"
                print(f"Scene {scene_id:02d} [{form_label}] — EXISTS, skip")
                continue

            pending[sid] = scene

        # Phase 2: Submit all pending
        submitted = {}
        for sid, scene in pending.items():
            if sid in tasks:
                submitted[sid] = tasks[sid]
                continue

            is_cat = scene.get("form") == "猫"
            form_label = "CAT" if is_cat else "HUMAN"
            ref_b64 = select_ref_fn(scene) if select_ref_fn else None

            print(f"Scene {sid} [{form_label}] — submitting...")
            try:
                prompt = build_prompt_fn(scene)
                task_id = self.create_image(prompt, ref_b64)
                submitted[sid] = task_id
                tasks[sid] = task_id
                if tasks_file:
                    with open(tasks_file, "w", encoding="utf-8") as f:
                        json.dump(tasks, f, ensure_ascii=False, indent=2)
                print(f"  task_id={task_id}")
            except Exception as e:
                print(f"  [SUBMIT ERROR] {e}")
            time.sleep(0.5)

        # Phase 3: Poll all
        print(f"\n{'='*50}")
        print(f"Polling {len(submitted)} tasks...")
        print(f"{'='*50}\n")

        retry_count = {}
        while submitted:
            for sid, task_id in list(submitted.items()):
                scene_id = int(sid)
                fname = f"scene_{scene_id:02d}.png"
                output_path = os.path.join(output_dir, fname)

                try:
                    img_url = self.poll_task(task_id, max_wait=30)
                    self.download_image(img_url, output_path)
                    del submitted[sid]
                    print(f"  Scene {sid} DONE ({len(submitted)} remaining)")
                except TimeoutError:
                    continue
                except Exception as e:
                    print(f"  Scene {sid} FAILED: {e}")
                    retries = retry_count.get(sid, 0)
                    if retries < 1:
                        print(f"  Retrying scene {sid}...")
                        retry_count[sid] = retries + 1
                        scene = pending.get(sid)
                        if scene:
                            try:
                                ref_b64 = select_ref_fn(scene) if select_ref_fn else None
                                prompt = build_prompt_fn(scene)
                                new_id = self.create_image(prompt, ref_b64)
                                submitted[sid] = new_id
                                tasks[sid] = new_id
                                if tasks_file:
                                    with open(tasks_file, "w", encoding="utf-8") as f:
                                        json.dump(tasks, f, ensure_ascii=False, indent=2)
                                print(f"  New task_id={new_id}")
                            except Exception as e2:
                                print(f"  Retry also failed: {e2}")
                                del submitted[sid]
                    else:
                        del submitted[sid]

            if submitted:
                time.sleep(5)

        generated = sum(
            1 for s in scenes
            if os.path.exists(os.path.join(output_dir, f"scene_{s['id']:02d}.png"))
        )
        return generated
