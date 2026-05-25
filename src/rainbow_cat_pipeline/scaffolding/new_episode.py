"""Interactive episode scaffolder for Rainbow Cat video series.

Creates directory structure, 脚本.json template, episode_config.yaml,
and pipeline scripts from Jinja2 templates.

Usage:
  rainbow-cat-new
  python -m rainbow_cat_pipeline.scaffolding.new_episode
"""

import os
import json
import sys

from jinja2 import Environment, PackageLoader


def _short_name(episode_num: int, topic: str) -> str:
    return f"第{episode_num}期_{topic}"


def _chinese_num(n: int) -> str:
    cn = {1: "一", 2: "二", 3: "三", 4: "四", 5: "五",
          6: "六", 7: "七", 8: "八", 9: "九", 10: "十"}
    return cn.get(n, str(n))


def _default_form_pattern(scene_count: int) -> list:
    pattern = ["人", "猫", "人", "猫", "人", "猫", "人", "猫", "人"]
    return [pattern[i % len(pattern)] for i in range(scene_count)]


def create_episode(episode_num: int, topic: str, title: str,
                   scene_count: int = 9, project_root: str = None,
                   talking_head_scenes: list = None) -> str:
    """Scaffold a new episode directory with all pipeline files.

    Returns the episode directory path.
    """
    if project_root is None:
        project_root = os.environ.get("RAINBOW_CAT_PROJECT_ROOT", ".")
    project_root = os.path.abspath(project_root)

    short = _short_name(episode_num, topic)
    episode_dir = os.path.join(project_root, short)
    num_cn = _chinese_num(episode_num)

    if talking_head_scenes is None:
        talking_head_scenes = [1]

    # Create directory structure
    os.makedirs(os.path.join(episode_dir, "分镜图"), exist_ok=True)
    os.makedirs(os.path.join(episode_dir, "配音分场景"), exist_ok=True)
    print(f"  Created: {episode_dir}")

    # ---- 脚本.json template ----
    form_pattern = _default_form_pattern(scene_count)
    scenes = []
    for i in range(scene_count):
        sid = i + 1
        is_human = form_pattern[i] == "人"
        scenes.append({
            "id": sid,
            "form": "人" if is_human else "猫",
            "dialogue": f"[第{num_cn}集第{sid}场台词——待填写]" if is_human else "",
            "duration_sec": 7.0 if is_human else 4.0,
            "visual": f"[{'人' if is_human else '猫'}形态] 画面描述——待填写，包括构图、动作、表情、光影",
            "text_overlay": "[字幕覆盖——待填写]",
        })

    script = {
        "episode": episode_num,
        "title": title,
        "series": "彩虹喵讲知识·特别篇",
        "video_type": "meme_skit",
        "talking_head_scenes": talking_head_scenes,
        "unified_background": {
            "name": "彩虹喵的温馨卧室",
            "description": (
                "A cozy pastel-colored 3D rendered bedroom. Soft lavender walls "
                "with twinkling fairy lights. Small white desk with cute stationery, "
                "a glowing holographic monitor, and a plush cat doll. Window with "
                "soft pink curtains showing a night sky. Fluffy round rug, beanbag "
                "chair, crescent moon lamp casting warm light."
            ),
        },
        "scenes": scenes,
    }

    script_path = os.path.join(episode_dir, "脚本.json")
    with open(script_path, "w", encoding="utf-8") as f:
        json.dump(script, f, ensure_ascii=False, indent=2)
    print(f"  Created: 脚本.json ({scene_count} scenes)")

    # ---- Jinja2 templates ----
    env = Environment(
        loader=PackageLoader("rainbow_cat_pipeline", "templates"),
        keep_trailing_newline=True,
    )

    # Default visual config (user edits after scaffolding)
    default_style_3d = (
        "Pixar-style 3D CGI animation, photorealistic rendering, volumetric lighting, "
        "subsurface scattering, 8K, cinematic depth of field, NOT 2D anime."
    )
    default_char_human = (
        "Rainbow-haired girl (pink/blue/purple/yellow gradient hair), "
        "Pixar-style 3D, expressive face."
    )
    default_char_cat = (
        "Tiny fluffy rainbow-colored cat (pink/blue/purple/yellow fur), "
        "big round eyes, expressive tail and ears, Pixar-style 3D."
    )

    # Common template variables
    common_vars = {
        "episode_dir": episode_dir,
        "episode_num": episode_num,
        "episode_title": title,
        "episode_short_name": short,
    }

    # Render episode_config.yaml
    config_template = env.get_template("episode_config.yaml.j2")
    config_yaml = config_template.render(
        episode_num=episode_num,
        episode_title=title,
        scene_count=scene_count,
    )
    config_path = os.path.join(episode_dir, "episode_config.yaml")
    with open(config_path, "w", encoding="utf-8") as f:
        f.write(config_yaml)
    print(f"  Created: episode_config.yaml")

    # Render pipeline scripts
    script_templates = [
        ("generate_storyboard.py.j2", "generate_storyboard.py"),
        ("generate_voiceover.py.j2", "generate_voiceover.py"),
        ("build_video.py.j2", "build_video.py"),
    ]

    for template_name, output_name in script_templates:
        template = env.get_template(template_name)
        tvars = dict(common_vars)
        if template_name == "generate_storyboard.py.j2":
            tvars["episode_config"] = {
                "style_3d": default_style_3d,
                "char_human": default_char_human,
                "char_cat": default_char_cat,
            }
        rendered = template.render(**tvars)
        out_path = os.path.join(episode_dir, output_name)
        with open(out_path, "w", encoding="utf-8") as f:
            f.write(rendered)
        print(f"  Created: {output_name}")

    return episode_dir


def main():
    print("=" * 50)
    print(" 彩虹喵讲知识 — 新期数脚手架")
    print("=" * 50)

    # Project root
    project_root = os.environ.get("RAINBOW_CAT_PROJECT_ROOT", ".")
    print(f"\nProject root: {os.path.abspath(project_root)}")

    try:
        episode_num = int(input("Episode number (e.g., 10): ").strip())
    except ValueError:
        print("Invalid number. Aborting.")
        return

    topic = input("Topic short name (e.g., AI求职诈骗): ").strip()
    if not topic:
        print("Topic required. Aborting.")
        return

    title = input("Full title (e.g., AI求职诈骗：你的简历被AI卖了): ").strip()
    if not title:
        title = topic

    try:
        scene_count = input("Number of scenes [9]: ").strip()
        scene_count = int(scene_count) if scene_count else 9
    except ValueError:
        scene_count = 9

    print()
    print("Creating episode structure...")

    episode_dir = create_episode(
        episode_num=episode_num,
        topic=topic,
        title=title,
        scene_count=scene_count,
        project_root=project_root,
    )

    short = _short_name(episode_num, topic)
    print(f"""
{'='*50}
 [SUCCESS] Episode {episode_num} scaffolded!

 Directory: {episode_dir}

 Next steps:
   1. Edit creative content:
      → Fill in dialogue, visual, text_overlay for each scene in 脚本.json
      → Customize bg_light, cinematic, motion_presets in episode_config.yaml
      → Add sfx_assignments for sound effect cues
   2. Generate images:
      python {episode_dir}\\generate_storyboard.py
   3. Generate voiceover:
      python {episode_dir}\\generate_voiceover.py
   4. (Optional) Generate talking head:
      rainbow-cat-talking-head --episode "{episode_dir}"
   5. Build video:
      python {episode_dir}\\build_video.py
   6. Quick preview (first 2 scenes):
      python {episode_dir}\\build_video.py --preview
{'='*50}
""")


if __name__ == "__main__":
    main()
