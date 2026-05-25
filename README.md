# Rainbow Cat Video Pipeline

AI-powered short video production pipeline — storyboard generation, TTS voiceover, talking head avatars, and final video assembly.

Designed for producing **彩虹喵讲知识** (Rainbow Cat Explains) meme/skit videos at scale.

## Architecture

```
 脚本.json          episode_config.yaml
     │                      │
     ├─ generate_storyboard.py ── Kling AI ──► 分镜图/ (scene images)
     │
     ├─ generate_voiceover.py ─── GPT-SoVITS ─► 配音分场景/ (dialogue audio)
     │
     ├─ talking_head.py ───────── belt/P-Video-Avatar ─► _talking_head/ (avatar clips)
     │
     └─ build_video.py ── ffmpeg zoompan + xfade + BGM + SFX + subtitles ──► 最终视频.mp4
```

## Quick Start

### Prerequisites

- Python 3.10+
- ffmpeg + ffprobe on PATH
- Kling AI API credentials (for image generation)
- GPT-SoVITS installation (for voiceover — [setup guide](docs/setup.md))
- [belt CLI](https://cli.inference.sh) (optional, for talking head generation)

### Installation

```bash
git clone https://github.com/YOUR_USERNAME/rainbow-cat-video-pipeline.git
cd rainbow-cat-video-pipeline
pip install -e .
```

### Configuration

```bash
# Required: Kling AI credentials
set RAINBOW_CAT_KLING_AK=your_access_key
set RAINBOW_CAT_KLING_SK=your_secret_key

# Required: project root and reference images
set RAINBOW_CAT_PROJECT_ROOT=D:\彩虹喵讲知识

# Optional: GPT-SoVITS path
set RAINBOW_CAT_TTS_GPT_ROOT=D:\GPT-SoVITS
```

See [Configuration Guide](docs/configuration.md) for all options.

### Create a New Episode

```bash
rainbow-cat-new
```

Follow the prompts to scaffold a new episode with all required files.

### Migrate an Existing Episode

```bash
rainbow-cat-migrate --episode "D:\彩虹喵讲知识\第9期_AI虚拟恋人"
```

Extracts hardcoded config from old `.py` files into `episode_config.yaml`.

## Pipeline Steps

| Step | Command | Description |
|------|---------|-------------|
| 1. Scaffold | `rainbow-cat-new` | Create episode directory, templates, script JSON |
| 2. Storyboard | `python generate_storyboard.py` | Generate images via Kling AI |
| 3. Voiceover | `python generate_voiceover.py` | Generate TTS audio via GPT-SoVITS |
| 4. Talking Head | `rainbow-cat-talking-head --episode DIR` | Animate avatar with belt/P-Video-Avatar |
| 5. Build | `python build_video.py` | Assemble final video |
| 6. Preview | `python build_video.py --preview` | Quick render of first 2 scenes |

## Package Structure

```
src/rainbow_cat_pipeline/
├── config.py              # Configuration system (env vars + YAML)
├── audio/                 # Audio processing (no external APIs)
│   ├── bgm_mixer.py       # Procedural lo-fi background music
│   ├── sfx_library.py     # Procedural sound effects
│   ├── cleanup.py         # Audio post-processing
│   └── benchmark.py       # TTS quality benchmarking
├── pipeline/
│   ├── preflight.py       # Pre-generation validation + prompt builder
│   └── talking_head.py    # Belt/P-Video-Avatar integration
├── services/
│   └── kling.py           # Kling AI API client
├── scaffolding/
│   ├── new_episode.py     # Episode scaffolder
│   └── migrate_episode.py # Migrate old episodes to YAML config
└── templates/             # Jinja2 templates for per-episode scripts
    ├── episode_config.yaml.j2
    ├── generate_storyboard.py.j2
    ├── generate_voiceover.py.j2
    └── build_video.py.j2
```

## Features

- **Procedural audio**: BGM and SFX generated purely from numpy/scipy — no external audio files needed
- **Camera motion**: Per-scene ffmpeg zoompan expression presets (Ken Burns, push-in, pull-back, shake)
- **Talking head**: Optional P-Video-Avatar integration for avatar video segments
- **ASS subtitles**: Cute styled subtitles with configurable font, color, and outline
- **Preflight checks**: Prompt length validation, image brightness normalization, build config review
- **Parallel generation**: Kling images submitted in parallel with resume-from-tasks.json

## License

MIT — see [LICENSE](LICENSE) for details.
