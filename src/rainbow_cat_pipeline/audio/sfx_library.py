"""Procedural sound effect library for comedy videos.

All SFX are generated from numpy/scipy — no external audio files needed.
Each generator returns (audio: float32 ndarray, sr: int) at 44100 Hz mono.

Usage:
  from rainbow_cat_pipeline.audio import render_sfx, list_sfx
  audio, sr = render_sfx("cat_keyboard")
  save_sfx("countdown_tick", "./output_dir")
"""

import numpy as np
from scipy import signal

SR = 44100

SFX_GENERATORS = {}

def _register(name):
    def decorator(fn):
        SFX_GENERATORS[name] = fn
        return fn
    return decorator


def _fade(audio, sr, ms=5):
    n = int(ms / 1000 * sr)
    if n < 2 or n * 2 >= len(audio):
        return audio
    fade_in = np.linspace(0, 1, n)
    fade_out = np.linspace(1, 0, n)
    audio[:n] *= fade_in
    audio[-n:] *= fade_out
    return audio


def _click(sr, freq, duration_ms, vol=0.6):
    t = np.linspace(0, duration_ms / 1000, int(sr * duration_ms / 1000), endpoint=False)
    env = np.exp(-t * 60)
    return np.sin(2 * np.pi * freq * t) * env * vol


@_register("cat_keyboard")
def generate_cat_keyboard(duration=1.5):
    n_clicks = np.random.randint(8, 15)
    audio = np.zeros(int(duration * SR), dtype=np.float32)
    for _ in range(n_clicks):
        t_start = np.random.uniform(0, duration - 0.1)
        freq = np.random.uniform(800, 3000)
        dur_ms = np.random.uniform(15, 45)
        click = _click(SR, freq, dur_ms, vol=np.random.uniform(0.3, 0.6))
        start_idx = int(t_start * SR)
        end_idx = min(start_idx + len(click), len(audio))
        audio[start_idx:end_idx] += click[:end_idx - start_idx]
    audio = _fade(audio, SR)
    audio *= 0.8 / max(np.abs(audio).max(), 1e-8)
    return audio.astype(np.float32), SR


@_register("screen_glitch")
def generate_screen_glitch(duration=1.0):
    audio = np.zeros(int(duration * SR), dtype=np.float32)
    sr = SR
    pos = 0
    while pos < len(audio):
        burst_len = int(np.random.uniform(0.03, 0.12) * sr)
        silence_len = int(np.random.uniform(0.02, 0.06) * sr)
        burst_end = min(pos + burst_len, len(audio))
        noise = np.random.randn(burst_end - pos).astype(np.float32)
        sos = signal.butter(4, [1000, 5000], btype='bandpass', fs=sr, output='sos')
        noise = signal.sosfilt(sos, noise)
        noise *= 0.4
        noise = np.round(noise * 4) / 4
        audio[pos:burst_end] = noise
        pos = burst_end + silence_len
    audio = _fade(audio, SR)
    audio *= 0.85 / max(np.abs(audio).max(), 1e-8)
    return audio.astype(np.float32), SR


@_register("paper_rustle")
def generate_paper_rustle(duration=1.0):
    sr = SR
    audio = np.random.randn(int(duration * sr)).astype(np.float32)
    sos = signal.butter(4, [2000, 8000], btype='bandpass', fs=sr, output='sos')
    audio = signal.sosfilt(sos, audio)
    t = np.linspace(0, duration, len(audio), endpoint=False)
    mod_freq = np.random.uniform(10, 20)
    mod = 0.5 + 0.5 * np.sin(2 * np.pi * mod_freq * t + np.random.uniform(0, 2*np.pi))
    audio *= mod
    audio = _fade(audio, sr)
    audio *= 0.6 / max(np.abs(audio).max(), 1e-8)
    return audio.astype(np.float32), SR


@_register("countdown_tick")
def generate_countdown_tick(count=3, interval=0.6):
    sr = SR
    tick_len = int(0.06 * sr)
    total = int((count - 1) * interval * sr) + tick_len
    audio = np.zeros(total, dtype=np.float32)

    for i in range(count):
        t_start = int(i * interval * sr)
        t = np.linspace(0, 0.06, tick_len, endpoint=False)
        tick = np.sign(np.sin(2 * np.pi * 800 * t)).astype(np.float32)
        if i == count - 1:
            t = np.linspace(0, 0.04, tick_len, endpoint=False)
            tick = np.sign(np.sin(2 * np.pi * 1000 * t)).astype(np.float32)
        env = np.exp(-t * 40)
        tick = tick * env * 0.5
        audio[t_start:t_start + len(tick)] = tick

    audio = _fade(audio, sr, ms=10)
    audio *= 0.9 / max(np.abs(audio).max(), 1e-8)
    return audio.astype(np.float32), SR


@_register("cartoon_fail")
def generate_cartoon_fail(duration=1.5):
    sr = SR
    t = np.linspace(0, duration, int(duration * sr), endpoint=False)
    freq = 800 * np.exp(-1.5 * t)
    phase = 2 * np.pi * np.cumsum(freq) / sr
    audio = 2 * np.abs(2 * (phase / (2 * np.pi) - np.floor(phase / (2 * np.pi) + 0.5))) - 1
    vibrato = 1 + 0.3 * np.sin(2 * np.pi * 8 * t)
    audio *= vibrato.astype(np.float32)
    env = np.exp(-1.5 * t)
    audio = (audio * env * 0.6).astype(np.float32)
    audio = _fade(audio, sr)
    audio *= 0.9 / max(np.abs(audio).max(), 1e-8)
    return audio.astype(np.float32), SR


@_register("victory_chime")
def generate_victory_chime(duration=1.2):
    sr = SR
    notes = [523.25, 659.25, 783.99, 1046.5]
    note_len = int(0.15 * sr)
    ring_len = int(0.5 * sr)
    total = note_len * len(notes) + ring_len
    audio = np.zeros(total, dtype=np.float32)

    for i, freq in enumerate(notes):
        t_start = i * note_len
        if i == len(notes) - 1:
            this_len = note_len + ring_len
        else:
            this_len = note_len

        t = np.linspace(0, this_len / sr, this_len, endpoint=False)
        env = np.ones(this_len)
        attack = int(0.01 * sr)
        release = int(0.03 * sr)
        env[:attack] = np.linspace(0, 1, min(attack, this_len))
        env[-release:] = np.linspace(1, 0, min(release, this_len))
        tone = (np.sin(2 * np.pi * freq * t) +
                0.15 * np.sin(2 * np.pi * freq * 3 * t))
        if i == len(notes) - 1:
            ring_env = np.exp(-3 * t)
            tone = tone * ring_env * 0.4
        else:
            tone = tone * env * 0.5
        end = min(t_start + len(tone), len(audio))
        audio[t_start:end] = tone[:end - t_start].astype(np.float32)

    audio = _fade(audio, sr)
    audio *= 0.92 / max(np.abs(audio).max(), 1e-8)
    return audio.astype(np.float32), SR


# ===== Public API =====

def render_sfx(name, **kwargs):
    """Render a named SFX. Returns (audio: float32 ndarray, sr: int)."""
    if name not in SFX_GENERATORS:
        raise ValueError(f"Unknown SFX '{name}'. Available: {list(SFX_GENERATORS.keys())}")
    return SFX_GENERATORS[name](**kwargs)


def save_sfx(name, output_dir, **kwargs):
    """Render and save SFX to WAV. Returns filepath."""
    import soundfile as sf
    import os
    audio, sr = render_sfx(name, **kwargs)
    path = os.path.join(output_dir, f"sfx_{name}.wav")
    sf.write(path, audio, sr)
    return path


def list_sfx():
    """Return list of registered SFX names."""
    return sorted(SFX_GENERATORS.keys())


def render_all(output_dir):
    """Pre-render all SFX to WAV files."""
    import os
    os.makedirs(output_dir, exist_ok=True)
    for name in SFX_GENERATORS:
        save_sfx(name, output_dir)
