"""Audio subpackage — procedural generators and post-processing."""

from rainbow_cat_pipeline.audio.bgm_mixer import render_bgm, generate_lofi_loop
from rainbow_cat_pipeline.audio.sfx_library import render_sfx, save_sfx, list_sfx, render_all
from rainbow_cat_pipeline.audio.cleanup import clean_reference, clean_output
from rainbow_cat_pipeline.audio.benchmark import run_benchmark

__all__ = [
    "render_bgm", "generate_lofi_loop",
    "render_sfx", "save_sfx", "list_sfx", "render_all",
    "clean_reference", "clean_output",
    "run_benchmark",
]
