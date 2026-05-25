# Configuration Reference

## Overview

Configuration uses three layers (later overrides earlier):

1. **Dataclass defaults** — sensible fallback values in `config.py`
2. **Environment variables** — `RAINBOW_CAT_*` prefixed
3. **Project YAML** — `rainbow_cat_config.yaml` in project root

Credentials (Kling AK/SK) are **only** read from environment variables — never from YAML files.

## Environment Variables

### Kling AI (Image Generation)

| Variable | Default | Description |
|----------|---------|-------------|
| `RAINBOW_CAT_KLING_AK` | — | Kling API access key (**required**) |
| `RAINBOW_CAT_KLING_SK` | — | Kling API secret key (**required**) |
| `RAINBOW_CAT_KLING_BASE_URL` | `https://api-beijing.klingai.com` | API base URL |
| `RAINBOW_CAT_KLING_MODEL` | `kling-v2-1` | Model name |
| `RAINBOW_CAT_KLING_N` | `1` | Images per generation |
| `RAINBOW_CAT_KLING_ASPECT_RATIO` | `9:16` | Image aspect ratio |
| `RAINBOW_CAT_KLING_IMAGE_FIDELITY` | `0.7` | Reference image fidelity (0-1) |
| `RAINBOW_CAT_KLING_POLL_MAX_WAIT` | `600` | Max poll seconds per task |
| `RAINBOW_CAT_KLING_POLL_INTERVAL` | `5` | Seconds between poll checks |

### TTS (GPT-SoVITS)

| Variable | Default | Description |
|----------|---------|-------------|
| `RAINBOW_CAT_TTS_GPT_ROOT` | `GPT-SoVITS` | Path to GPT-SoVITS repo |
| `RAINBOW_CAT_TTS_REF_AUDIO` | `ref_hq_32k.wav` | Reference audio for voice cloning |
| `RAINBOW_CAT_TTS_PROMPT_TEXT` | — | Text of reference audio |
| `RAINBOW_CAT_TTS_PROMPT_LANG` | `zh` | Language of prompt text |
| `RAINBOW_CAT_TTS_DEVICE` | `cpu` | Device: `cpu`, `cuda`, `mps` |
| `RAINBOW_CAT_TTS_IS_HALF` | `false` | Use FP16 inference |
| `RAINBOW_CAT_TTS_TOP_K` | `15` | Sampling top-k |
| `RAINBOW_CAT_TTS_TOP_P` | `1.0` | Sampling top-p |
| `RAINBOW_CAT_TTS_TEMPERATURE` | `0.95` | Sampling temperature |
| `RAINBOW_CAT_TTS_SPEED_FACTOR` | `1.0` | Speech speed multiplier |
| `RAINBOW_CAT_TTS_SEED` | `42` | Random seed |
| `RAINBOW_CAT_TTS_GOLDEN_REF` | — | Golden reference for benchmark |

### Video Output

| Variable | Default | Description |
|----------|---------|-------------|
| `RAINBOW_CAT_VIDEO_TARGET_W` | `1080` | Output width |
| `RAINBOW_CAT_VIDEO_TARGET_H` | `1920` | Output height |
| `RAINBOW_CAT_VIDEO_TARGET_FPS` | `25` | Output framerate |

### Belt/Talking Head

| Variable | Default | Description |
|----------|---------|-------------|
| `RAINBOW_CAT_BELT_EXE` | Auto-detect | Path to belt.exe |

### Build Defaults

| Variable | Default | Description |
|----------|---------|-------------|
| `RAINBOW_CAT_BUILD_TRANSITION_TYPE` | `coverleft` | ffmpeg xfade transition |
| `RAINBOW_CAT_BUILD_TRANSITION_DUR` | `0.5` | Transition duration (seconds) |
| `RAINBOW_CAT_BUILD_FONT_NAME` | — | ASS subtitle font |

### Project Paths

| Variable | Default | Description |
|----------|---------|-------------|
| `RAINBOW_CAT_PROJECT_ROOT` | `.` | Project root directory |
| `RAINBOW_CAT_REF_HUMAN_1` | Auto-detect | Human full-body reference |
| `RAINBOW_CAT_REF_HUMAN_2` | — | Human alt reference |
| `RAINBOW_CAT_REF_CAT_1` | — | Cat full-body reference |
| `RAINBOW_CAT_REF_CAT_2` | — | Cat alt reference |
| `RAINBOW_CAT_DEFAULT_REF_IMAGE` | Auto-detect | Default human reference |
| `RAINBOW_CAT_CLOSEUP_REF_IMAGE` | Auto-detect | Human close-up reference |
| `RAINBOW_CAT_DEFAULT_REF_IMAGE_V` | — | Vertical default reference |
| `RAINBOW_CAT_CLOSEUP_REF_IMAGE_V` | — | Vertical close-up reference |

## Project YAML (`rainbow_cat_config.yaml`)

Non-sensitive project-level config. Example:

```yaml
project_root: "D:\\MyProject"

character_refs:
  human_1: "人物彩虹喵/人/立绘_1.png"
  human_2: "人物彩虹喵/人/立绘_2.png"
  cat_1: "人物彩虹喵/猫/猫立绘_1.png"
  cat_2: "人物彩虹喵/猫/猫立绘_2.png"

video:
  target_w: 1080
  target_h: 1920
  target_fps: 25
  resolution: "1080p"

belt:
  belt_exe: "D:\\belt\\belt.exe"

build:
  font_name: "Microsoft YaHei"
  font_size: 56
  talking_head_scenes: [1]
  talking_head_max_dur: 4.0
  form_pattern: ["人", "猫", "人", "猫", "人", "猫", "人", "猫", "人"]

tts:
  gpt_root: "D:\\GPT-SoVITS"
  ref_audio: "ref_hq_32k.wav"
  golden_ref: "golden_ref.wav"
  prompt_text: "参考音频对应的文本内容"
  prompt_lang: "zh"
```

## Episode Config (`episode_config.yaml`)

Each episode has its own `episode_config.yaml` for creative content:

| Field | Type | Description |
|-------|------|-------------|
| `style_3d` | string | Visual style descriptor appended to every prompt |
| `char_human` | string | Human character description |
| `char_cat` | string | Cat character description |
| `bg_light` | dict[int, str] | Per-scene background + lighting description |
| `cinematic` | dict[int, str] | Per-scene shot type, action, composition |
| `motion_presets` | dict[int, object] | Per-scene ffmpeg zoompan expressions |
| `sfx_assignments` | list[object] | Sound effect cues |

### Motion Preset Format

```yaml
motion_presets:
  1:
    z_expr: "min(zoom+0.05/max(N,1),1.05)"   # N = frame count at render time
    x_expr: "iw/2-(iw/zoom/2)"
    y_expr: "ih/2-(ih/zoom/2)"
    desc: "Standard Ken Burns"                  # Human-readable label
```

### SFX Assignment Format

```yaml
sfx_assignments:
  - name: "cat_keyboard"        # SFX name from sfx_library
    scene_offset_index: 3      # 0-based scene list index
    time_offset: 0.4           # seconds from scene start
    volume: 0.45               # 0.0-1.0 mix level
```

Available SFX names: `cat_keyboard`, `screen_glitch`, `paper_rustle`, `countdown_tick`, `cartoon_fail`, `victory_chime`
