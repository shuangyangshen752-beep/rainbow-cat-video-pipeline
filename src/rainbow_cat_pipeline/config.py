"""Configuration system for Rainbow Cat Video Pipeline.

Three-layer resolution:
  1. Dataclass defaults (sensible fallbacks)
  2. Environment variables (RAINBOW_CAT_*)
  3. Project YAML file (rainbow_cat_config.yaml in project root)

Credentials (KLING_AK, KLING_SK) are ONLY read from environment variables,
never from YAML config files.
"""

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional, Dict, List


# ===== Sub-configs =====

@dataclass
class KlingConfig:
    """Kling AI image generation API settings."""
    access_key: str = ""
    secret_key: str = ""
    base_url: str = "https://api-beijing.klingai.com"
    model: str = "kling-v2-1"
    n: int = 1
    aspect_ratio: str = "9:16"
    image_reference: str = "subject"
    image_fidelity: float = 0.7
    poll_max_wait: int = 600
    poll_interval: int = 5


@dataclass
class TTSConfig:
    """GPT-SoVITS TTS paths and inference parameters."""
    gpt_root: str = "GPT-SoVITS"
    ref_audio: str = "ref_hq_32k.wav"
    prompt_text: str = ""
    prompt_lang: str = "zh"
    t2s_weights: str = ""
    vits_weights: str = ""
    bert_base: str = ""
    cnhhubert_base: str = ""
    device: str = "cpu"
    is_half: bool = False
    version: str = "v2"
    top_k: int = 15
    top_p: float = 1.0
    temperature: float = 0.95
    speed_factor: float = 1.0
    seed: int = 42
    batch_size: int = 1
    parallel_infer: bool = True
    repetition_penalty: float = 1.5
    text_split_method: str = "cut1"
    golden_ref: str = ""


@dataclass
class VideoConfig:
    """Output video specifications."""
    target_w: int = 1080
    target_h: int = 1920
    target_fps: int = 25
    resolution: str = "1080p"


@dataclass
class BeltConfig:
    """Belt CLI (inference.sh) settings for P-Video-Avatar."""
    belt_exe: str = ""
    pvavatar_app: str = "pruna/p-video-avatar"
    poll_interval: int = 10
    timeout: int = 600
    cost_per_sec: Dict[str, float] = field(default_factory=lambda: {
        "720p": 0.025, "1080p": 0.045,
    })


@dataclass
class BuildDefaults:
    """Video assembly defaults."""
    transition_type: str = "coverleft"
    transition_dur: float = 0.5
    font_name: str = ""
    font_size: int = 56
    font_color: str = "&HFF8FBFFF"
    outline_color: str = "&H00FFE4D0FF"
    outline_width: float = 3.0
    silent_scene_pct: float = 0.5
    silent_scene_max: float = 2.0
    talking_head_scenes: List[int] = field(default_factory=lambda: [1])
    talking_head_max_dur: float = 4.0
    form_pattern: List[str] = field(default_factory=lambda: [
        "人", "猫", "人", "猫", "人", "猫", "人", "猫", "人",
    ])
    chars_per_sec: float = 3.1


# ===== Root config =====

@dataclass
class PipelineConfig:
    """Root configuration aggregating all sub-configs."""
    project_root: str = ""

    # Reference image paths (relative to project_root or absolute)
    character_dir: str = ""
    closeup_dir: str = ""
    default_ref_image: str = ""
    closeup_ref_image: str = ""
    default_ref_image_v: str = ""
    closeup_ref_image_v: str = ""
    ref_human_1: str = ""
    ref_human_2: str = ""
    ref_cat_1: str = ""
    ref_cat_2: str = ""

    # Sub-configs
    kling: KlingConfig = field(default_factory=KlingConfig)
    tts: TTSConfig = field(default_factory=TTSConfig)
    video: VideoConfig = field(default_factory=VideoConfig)
    belt: BeltConfig = field(default_factory=BeltConfig)
    build: BuildDefaults = field(default_factory=BuildDefaults)

    def episode_paths(self, episode_dir: str) -> Dict[str, str]:
        """Return standard paths for an episode directory."""
        return {
            "base": episode_dir,
            "script": os.path.join(episode_dir, "脚本.json"),
            "images": os.path.join(episode_dir, "分镜图"),
            "audio": os.path.join(episode_dir, "配音分场景"),
            "talking_head": os.path.join(episode_dir, "_talking_head"),
            "temp_build": os.path.join(episode_dir, "_temp_build"),
            "norm_imgs": os.path.join(episode_dir, "_temp_build", "norm_imgs"),
        }


# ===== Loading =====

def _apply_env_overrides(config: PipelineConfig, prefix: str) -> PipelineConfig:
    """Apply environment variable overrides to config."""
    env = os.environ

    def _get(key: str, default: str = ""):
        return env.get(f"{prefix}{key}", default)

    def _get_path(key: str, default: str = ""):
        val = env.get(f"{prefix}{key}", default)
        return val

    def _get_int(key: str, default: int) -> int:
        val = env.get(f"{prefix}{key}", "")
        return int(val) if val else default

    def _get_float(key: str, default: float) -> float:
        val = env.get(f"{prefix}{key}", "")
        return float(val) if val else default

    def _get_bool(key: str, default: bool) -> bool:
        val = env.get(f"{prefix}{key}", "").lower()
        if val in ("1", "true", "yes"):
            return True
        if val in ("0", "false", "no"):
            return False
        return default

    # Project
    if v := _get("PROJECT_ROOT"): config.project_root = v
    if v := _get("CHARACTER_DIR"): config.character_dir = v
    if v := _get("REF_HUMAN_1"): config.ref_human_1 = v
    if v := _get("REF_HUMAN_2"): config.ref_human_2 = v
    if v := _get("REF_CAT_1"): config.ref_cat_1 = v
    if v := _get("REF_CAT_2"): config.ref_cat_2 = v
    if v := _get("DEFAULT_REF_IMAGE"): config.default_ref_image = v
    if v := _get("CLOSEUP_REF_IMAGE"): config.closeup_ref_image = v
    if v := _get("DEFAULT_REF_IMAGE_V"): config.default_ref_image_v = v
    if v := _get("CLOSEUP_REF_IMAGE_V"): config.closeup_ref_image_v = v

    # Kling
    if v := _get("KLING_AK"): config.kling.access_key = v
    if v := _get("KLING_SK"): config.kling.secret_key = v
    if v := _get("KLING_BASE_URL"): config.kling.base_url = v
    if v := _get("KLING_MODEL"): config.kling.model = v
    if v := _get("KLING_ASPECT_RATIO"): config.kling.aspect_ratio = v
    if v := _get("KLING_IMAGE_FIDELITY"): config.kling.image_fidelity = float(v)
    if v := _get_int("KLING_N", 0): config.kling.n = v
    if v := _get_int("KLING_POLL_MAX_WAIT", 0): config.kling.poll_max_wait = v
    if v := _get_int("KLING_POLL_INTERVAL", 0): config.kling.poll_interval = v

    # TTS
    if v := _get("TTS_GPT_ROOT"): config.tts.gpt_root = v
    if v := _get("TTS_REF_AUDIO"): config.tts.ref_audio = v
    if v := _get("TTS_PROMPT_TEXT"): config.tts.prompt_text = v
    if v := _get("TTS_PROMPT_LANG"): config.tts.prompt_lang = v
    if v := _get("TTS_DEVICE"): config.tts.device = v
    if v := _get("TTS_GOLDEN_REF"): config.tts.golden_ref = v
    if v := _get_int("TTS_TOP_K", 0): config.tts.top_k = v
    if v := _get_float("TTS_TOP_P", 0): config.tts.top_p = v
    if v := _get_float("TTS_TEMPERATURE", 0): config.tts.temperature = v
    if v := _get_float("TTS_SPEED_FACTOR", 0): config.tts.speed_factor = v
    if v := _get_int("TTS_SEED", -1) != -1: config.tts.seed = v
    if v := _get_bool("TTS_IS_HALF", None) is not None: config.tts.is_half = v

    # Video
    if v := _get_int("VIDEO_TARGET_W", 0): config.video.target_w = v
    if v := _get_int("VIDEO_TARGET_H", 0): config.video.target_h = v
    if v := _get_int("VIDEO_TARGET_FPS", 0): config.video.target_fps = v
    if v := _get("VIDEO_RESOLUTION"): config.video.resolution = v

    # Belt
    if v := _get("BELT_EXE"): config.belt.belt_exe = v

    # Build
    if v := _get("BUILD_TRANSITION_TYPE"): config.build.transition_type = v
    if v := _get_float("BUILD_TRANSITION_DUR", 0): config.build.transition_dur = v
    if v := _get("BUILD_FONT_NAME"): config.build.font_name = v

    return config


def _apply_yaml_overrides(config: PipelineConfig, yaml_path: str) -> PipelineConfig:
    """Apply YAML config file overrides (credentials excluded)."""
    try:
        import yaml
        with open(yaml_path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}
    except Exception:
        return config

    # Project paths
    if "project_root" in data:
        config.project_root = data["project_root"]

    char_refs = data.get("character_refs", {})
    if "human_1" in char_refs: config.ref_human_1 = char_refs["human_1"]
    if "human_2" in char_refs: config.ref_human_2 = char_refs["human_2"]
    if "cat_1" in char_refs: config.ref_cat_1 = char_refs["cat_1"]
    if "cat_2" in char_refs: config.ref_cat_2 = char_refs["cat_2"]

    # Video
    video = data.get("video", {})
    if "target_w" in video: config.video.target_w = video["target_w"]
    if "target_h" in video: config.video.target_h = video["target_h"]
    if "target_fps" in video: config.video.target_fps = video["target_fps"]
    if "resolution" in video: config.video.resolution = video["resolution"]

    # Belt
    belt = data.get("belt", {})
    if "belt_exe" in belt: config.belt.belt_exe = belt["belt_exe"]

    # Build
    build = data.get("build", {})
    if "font_name" in build: config.build.font_name = build["font_name"]
    if "font_size" in build: config.build.font_size = build["font_size"]
    if "talking_head_scenes" in build: config.build.talking_head_scenes = build["talking_head_scenes"]
    if "talking_head_max_dur" in build: config.build.talking_head_max_dur = build["talking_head_max_dur"]
    if "form_pattern" in build: config.build.form_pattern = build["form_pattern"]

    # TTS (non-credential)
    tts = data.get("tts", {})
    if "gpt_root" in tts: config.tts.gpt_root = tts["gpt_root"]
    if "ref_audio" in tts: config.tts.ref_audio = tts["ref_audio"]
    if "golden_ref" in tts: config.tts.golden_ref = tts["golden_ref"]
    if "prompt_text" in tts: config.tts.prompt_text = tts["prompt_text"]
    if "prompt_lang" in tts: config.tts.prompt_lang = tts["prompt_lang"]

    return config


def _derive_paths(config: PipelineConfig) -> PipelineConfig:
    """Fill in derived character paths from project_root defaults."""
    pr = Path(config.project_root)

    # Belt auto-detection
    if not config.belt.belt_exe:
        default_belt = Path.home() / "belt" / "belt.exe"
        if default_belt.exists():
            config.belt.belt_exe = str(default_belt)

    # Character dir
    if not config.character_dir:
        default = pr / "人物彩虹喵" / "人"
        if default.exists():
            config.character_dir = str(default)

    # Default ref images (auto-detect from character_dir if not set)
    if config.character_dir:
        cd = Path(config.character_dir)
        if not config.default_ref_image:
            p = cd / "彩虹喵_全身立绘_1.png"
            if p.exists(): config.default_ref_image = str(p)
        if not config.closeup_dir:
            closeup = cd / "彩虹喵高清面部"
            if closeup.exists(): config.closeup_dir = str(closeup)
        if config.closeup_dir and not config.closeup_ref_image:
            p = Path(config.closeup_dir) / "人形态_微笑特写_1.png"
            if p.exists(): config.closeup_ref_image = str(p)

    if not config.ref_human_1 and config.default_ref_image:
        config.ref_human_1 = config.default_ref_image

    return config


def load_config(project_root: Optional[str] = None,
                env_prefix: str = "RAINBOW_CAT_") -> PipelineConfig:
    """Load pipeline configuration from environment and optional YAML.

    Resolution order:
      1. Dataclass defaults
      2. RAINBOW_CAT_* environment variables
      3. rainbow_cat_config.yaml in project root (if exists)

    Credentials (KLING_AK/KLING_SK) are ONLY from env vars, never YAML.
    """
    # Project root: explicit arg > env var > current directory
    if project_root is None:
        project_root = os.environ.get(f"{env_prefix}PROJECT_ROOT", ".")
    config = PipelineConfig(project_root=project_root)

    # Layer 2: Environment variables
    config = _apply_env_overrides(config, env_prefix)

    # Layer 3: Project YAML
    yaml_path = os.path.join(config.project_root, "rainbow_cat_config.yaml")
    if os.path.exists(yaml_path):
        config = _apply_yaml_overrides(config, yaml_path)

    # Derive auto-detected paths
    config = _derive_paths(config)

    return config
