# Setup Guide

## System Requirements

- **OS**: Windows 10+ (primary target), Linux/macOS (should work but untested)
- **Python**: 3.10 or later
- **GPU**: Not required (cloud APIs used for heavy lifting)
- **Disk**: ~2 GB per episode (images, audio, temp files, final video)

## Dependencies

### 1. Python Package

```bash
pip install -e .
```

### 2. ffmpeg

Download from [ffmpeg.org](https://ffmpeg.org/download.html) and add to PATH.

Verify:
```bash
ffmpeg -version
ffprobe -version
```

### 3. Kling AI (Required for Storyboard)

1. Register at [klingai.com](https://klingai.com)
2. Get API access key and secret key from the developer console
3. Set environment variables:

```bash
set RAINBOW_CAT_KLING_AK=your_access_key
set RAINBOW_CAT_KLING_SK=your_secret_key
```

### 4. GPT-SoVITS (Required for Voiceover)

GPT-SoVITS is a Chinese TTS engine. It must be installed separately since it's not a pip package.

1. Clone the repository:
```bash
git clone https://github.com/RVC-Boss/GPT-SoVITS.git
cd GPT-SoVITS
pip install -r requirements.txt
```

2. Download pretrained models (see GPT-SoVITS README)

3. Configure the path:
```bash
set RAINBOW_CAT_TTS_GPT_ROOT=D:\GPT-SoVITS
```

4. Prepare a reference audio file (32kHz WAV, 5-15 seconds of clear Chinese speech)

5. Configure TTS paths in `rainbow_cat_config.yaml` or environment variables:
```bash
set RAINBOW_CAT_TTS_REF_AUDIO=ref_hq_32k.wav
set RAINBOW_CAT_TTS_GOLDEN_REF=golden_ref.wav
set RAINBOW_CAT_TTS_PROMPT_TEXT=对应的参考音频文本
set RAINBOW_CAT_TTS_DEVICE=cuda
```

### 5. belt CLI (Optional, for Talking Head)

Install from [cli.inference.sh](https://cli.inference.sh):

```bash
curl -fsSL https://cli.inference.sh | sh
belt login
```

## Project Configuration

Create `rainbow_cat_config.yaml` in your project root:

```yaml
project_root: "D:\\彩虹喵讲知识"

character_refs:
  human_1: "D:\\彩虹喵讲知识\\人物彩虹喵\\人\\彩虹喵_全身立绘_1.png"
  human_2: "D:\\彩虹喵讲知识\\人物彩虹喵\\人\\彩虹喵_全身立绘_2.png"
  cat_1: "D:\\彩虹喵讲知识\\人物彩虹喵\\猫\\猫形态_立绘_1.png"
  cat_2: "D:\\彩虹喵讲知识\\人物彩虹喵\\猫\\猫形态_立绘_2.png"

video:
  target_w: 1080
  target_h: 1920
  target_fps: 25

build:
  font_name: "Microsoft YaHei"
  font_size: 56
  talking_head_scenes: [1]
  talking_head_max_dur: 4.0
  form_pattern: ["人", "猫", "人", "猫", "人", "猫", "人", "猫", "人"]
```

## Verify Installation

```bash
# Check package is installed
python -c "import rainbow_cat_pipeline; print(rainbow_cat_pipeline.__file__)"

# Test config loading
python -c "from rainbow_cat_pipeline.config import load_config; c = load_config('D:\\彩虹喵讲知识'); print(c.video)"
```

## Reference Images

Prepare these reference images for Kling image generation:

| Image | Description | Recommended Size |
|-------|-------------|------------------|
| Human full-body | Rainbow-haired girl, standing pose, front view | 1080x1920 |
| Human close-up | Rainbow-haired girl, face close-up, neutral expression | 1080x1920 |
| Cat full-body | Rainbow cat, full body visible | 1080x1920 |
| Cat close-up | Rainbow cat, face/head close-up | 1080x1920 |

Place them in `人物彩虹喵/人/` and `人物彩虹喵/猫/` under your project root.
