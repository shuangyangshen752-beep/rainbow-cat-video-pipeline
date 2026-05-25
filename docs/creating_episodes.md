# Creating Episodes

## Workflow Overview

Each episode follows a 6-step pipeline:

```
Scaffold → Storyboard → Voiceover → Talking Head → Build → Preview
```

## Step 1: Scaffold a New Episode

```bash
rainbow-cat-new
```

Interactive prompts:
- Episode number (e.g., `10`)
- Topic short name (e.g., `AI求职诈骗`)
- Full title (e.g., `AI求职诈骗：你的简历被AI卖了`)
- Number of scenes (default: `9`)

This creates:
```
第10期_AI求职诈骗/
├── 脚本.json              # Scene script (edit dialogue, visual, text_overlay)
├── episode_config.yaml    # Visual config (edit bg_light, cinematic, motion_presets)
├── generate_storyboard.py # Image generation script
├── generate_voiceover.py  # TTS voiceover script
├── build_video.py         # Video assembly script
├── 分镜图/                # (empty — populated in Step 2)
└── 配音分场景/            # (empty — populated in Step 3)
```

## Step 2: Edit Creative Content

### 脚本.json

Each scene needs:
- `dialogue` — Chinese dialogue text (human scenes only, cat scenes are silent)
- `visual` — Visual description for Kling image generation
- `text_overlay` — On-screen subtitle/caption text
- `form` — `"人"` (human) or `"猫"` (cat)
- `duration_sec` — Duration for silent scenes

The default `form_pattern` alternates: 人, 猫, 人, 猫, ...

### episode_config.yaml

**Background + Lighting (`bg_light`):**
```yaml
bg_light:
  1: "Cozy pastel 3D bedroom, warm golden hour light through window..."
  2: "Dark server room, blue LED glow, dramatic shadows..."
```

**Cinematic Direction (`cinematic`):**
```yaml
cinematic:
  1: "Medium shot, girl at desk, warm smile, looking at monitor, soft focus..."
  2: "Close-up low angle, cat on server rack, dramatic spy lighting..."
```

**Camera Motion (`motion_presets`):**
```yaml
motion_presets:
  1:
    z_expr: "min(zoom+0.05/max(N,1),1.05)"  # Slow push-in
    x_expr: "iw/2-(iw/zoom/2)"
    y_expr: "ih/2-(ih/zoom/2)"
    desc: "Gentle Ken Burns"
  2:
    z_expr: "1.02+sin(on*1.2)*0.02"         # Subtle shake
    x_expr: "iw/2-(iw/zoom/2)+sin(on*2.2)*5"
    y_expr: "ih/2-(ih/zoom/2)+cos(on*1.8)*4"
    desc: "Server room surveillance pan"
```

`N` is replaced with frame count at render time. `on` is ffmpeg's frame index.

**Sound Effects (`sfx_assignments`):**
```yaml
sfx_assignments:
  - name: "screen_glitch"
    scene_offset_index: 1    # During scene 2 (0-based)
    time_offset: 0.3         # 0.3s after scene starts
    volume: 0.35
```

## Step 3: Generate Storyboard Images

```bash
cd 第10期_AI求职诈骗
python generate_storyboard.py
```

This will:
1. Validate all prompts are under 2500 characters
2. Submit all scenes to Kling AI in parallel
3. Poll and download images to `分镜图/`
4. Save task IDs to `分镜图/tasks.json` for resume capability

If interrupted, re-run — it skips already-downloaded images.

## Step 4: Generate Voiceover

```bash
python generate_voiceover.py
```

Requires GPT-SoVITS to be installed and configured. Generates per-scene WAV files in `配音分场景/`.

Output files: `scene_01.wav`, `scene_02.wav`, ..., `full_voiceover.wav`

## Step 5: Generate Talking Head (Optional)

```bash
rainbow-cat-talking-head --episode "D:\...\第10期_AI求职诈骗"
```

Requires belt CLI and an inference.sh account. Generates `_talking_head/scene_XX_talk.mp4` files.

Only scenes listed in `talking_head_scenes` (from config) are processed.

## Step 6: Build Final Video

```bash
python build_video.py
```

This runs three checkpoints:
1. **Image brightness** — auto-normalizes dark/bright images
2. **Build config** — interactive review of transition/font settings
3. **Final render** — assembles video with transitions, audio mix, subtitles

### Preview Mode

```bash
python build_video.py --preview      # First 2 scenes
python build_video.py --preview=5    # First 5 scenes
```

### Audio Mix

The build script mixes three audio layers:
- **Dialogue** — per-scene WAV files from voiceover
- **BGM** — procedurally generated lo-fi background music with ducking
- **SFX** — procedurally generated sound effects at timed cues

## Tips

### Prompt Engineering for Kling

- Keep prompts under 2500 characters (validated by preflight)
- Use consistent style descriptors (`style_3d`) appended to every prompt
- Kling subject-reference mode works best with clear, front-facing reference images
- Vary shot types (close-up, medium, wide) for visual rhythm

### Motion Presets

- Ken Burns (slow zoom): `min(zoom+0.05/max(N,1),1.05)`
- Push-in: lower divisor = faster zoom
- Pull-back: `max(zoom-0.05/max(N,1),1.0)`
- Static with subtle float: `1.0+sin(on*0.06)*0.01`
- Shake/tremor: increase sin/cos frequency coefficients

### Scene Pacing

- Human dialogue scenes: ~7 seconds
- Cat reaction scenes: ~4 seconds
- Transitions: 0.5s coverleft (page-turn effect)
- Total for 9-scene episode: ~80-90 seconds
