"""Pipeline subpackage — core video production workflow."""

from rainbow_cat_pipeline.pipeline.preflight import (
    check_prompts, check_images, ask_build_config, validate_video,
    build_scene_prompt,
)
from rainbow_cat_pipeline.pipeline.talking_head import generate_talking_head

__all__ = [
    "check_prompts", "check_images", "ask_build_config", "validate_video",
    "build_scene_prompt",
    "generate_talking_head",
]
