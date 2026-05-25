"""Procedural lo-fi background music generator.

Generates simple background music loops using only numpy/scipy.
Target: quiet (-22 LUFS), non-distracting, works under dialogue.

Usage:
  from rainbow_cat_pipeline.audio import render_bgm
  audio, sr = render_bgm(30.0, style="lofi")
"""

import numpy as np
from scipy import signal

SR = 44100

NOTE = {
    "G2": 98.00, "A2": 110.00, "B2": 123.47,
    "C3": 130.81, "D3": 146.83, "E3": 164.81, "F3": 174.61,
    "G3": 196.00, "A3": 220.00, "B3": 246.94,
    "C4": 261.63, "D4": 293.66, "E4": 329.63, "F4": 349.23,
    "G4": 392.00, "A4": 440.00, "B4": 493.88,
    "C5": 523.25, "D5": 587.33, "E5": 659.25, "F5": 698.46,
    "G5": 783.99, "A5": 880.00, "B5": 987.77,
    "C6": 1046.50,
}


def _adsr(duration, sr, attack=0.03, decay=0.1, sustain=0.7, release=0.2):
    n = int(duration * sr)
    env = np.ones(n, dtype=np.float32)
    a = int(attack * sr)
    d = int(decay * sr)
    r = int(release * sr)
    if a > 0:
        env[:a] = np.linspace(0, 1, min(a, n))
    if d > 0 and a < n:
        d_end = min(a + d, n)
        env[a:d_end] = np.linspace(1, sustain, d_end - a)
    if r > 0 and n - r > a:
        env[n-r:] = np.linspace(sustain, 0, min(r, n))
    return env


def _note_tone(freq, duration, sr, waveform="sine"):
    n = int(duration * sr)
    t = np.linspace(0, duration, n, endpoint=False)
    if waveform == "sine":
        tone = np.sin(2 * np.pi * freq * t)
    elif waveform == "triangle":
        tone = 2 * np.abs(2 * (t * freq - np.floor(t * freq + 0.5))) - 1
    else:
        tone = np.sin(2 * np.pi * freq * t)
    tone = tone + 0.2 * np.sin(2 * np.pi * freq * 2 * t)
    env = _adsr(duration, sr)
    return (tone * env).astype(np.float32)


def generate_lofi_loop(duration=30.0, bpm=85):
    """Generate a lo-fi BGM loop.

    Chord progression: Cmaj7 - Am7 - Fmaj7 - G7 (I-vi-IV-V in C)
    Adds bass line, pluck melody, and vinyl crackle layer.
    """
    sr = SR
    beat_dur = 60.0 / bpm
    chord_dur = beat_dur * 2

    chords = [
        [NOTE["C4"], NOTE["E4"], NOTE["G4"], NOTE["B4"]],
        [NOTE["A3"], NOTE["C4"], NOTE["E4"], NOTE["G4"]],
        [NOTE["F3"], NOTE["A3"], NOTE["C4"], NOTE["E4"]],
        [NOTE["G3"], NOTE["B3"], NOTE["D4"], NOTE["F4"]],
    ]
    bass_notes = [
        [NOTE["C3"], NOTE["G3"]],
        [NOTE["A2"], NOTE["E3"]],
        [NOTE["F3"], NOTE["C4"]],
        [NOTE["G2"], NOTE["D3"]],
    ]
    melody_notes = [
        NOTE["E5"], NOTE["C5"], NOTE["A4"], NOTE["B4"],
    ]

    n_beats = int(duration / beat_dur)
    pattern_len = len(chords)
    total_samples = int(duration * sr)
    audio = np.zeros(total_samples, dtype=np.float32)

    for beat in range(n_beats):
        ci = beat % pattern_len
        chord_start = beat * beat_dur

        chord_tone = np.zeros(int(chord_dur * sr), dtype=np.float32)
        for note_freq in chords[ci]:
            chord_tone += _note_tone(note_freq, chord_dur, sr, "sine") * 0.08
        bass_freq = bass_notes[ci][beat % 2]
        bass_tone = _note_tone(bass_freq, beat_dur, sr, "sine") * 0.15
        pad_start = int(chord_start * sr)
        pad_end = min(pad_start + len(chord_tone), total_samples)
        audio[pad_start:pad_end] += chord_tone[:pad_end - pad_start]
        audio[pad_start:pad_start + len(bass_tone)] += bass_tone.astype(np.float32)

        if beat % 2 == 0:
            mel = _note_tone(melody_notes[ci], beat_dur * 1.5, sr, "triangle") * 0.12
            mel_end = min(pad_start + len(mel), total_samples)
            audio[pad_start:mel_end] += mel[:mel_end - pad_start]

    crackle = np.random.randn(total_samples).astype(np.float32)
    sos = signal.butter(4, [3000, 8000], btype='bandpass', fs=sr, output='sos')
    crackle = signal.sosfilt(sos, crackle)
    crackle *= 0.015

    t = np.linspace(0, duration, total_samples, endpoint=False)
    wow = 1 + 0.05 * np.sin(2 * np.pi * 0.5 * t + 0.3)

    mixed = (audio * wow + crackle).astype(np.float32)

    peak = np.abs(mixed).max()
    if peak > 1e-8:
        mixed *= 0.25 / peak

    return mixed, sr


def render_bgm(duration, style="lofi", output_path=None):
    """Generate BGM of specified duration.

    Args:
        duration: Length in seconds.
        style: "lofi" or "silent".
        output_path: If set, saves to WAV file.

    Returns:
        (audio: float32 ndarray, sr: int)
    """
    if style == "lofi":
        audio, sr = generate_lofi_loop(duration)
    elif style == "silent":
        audio = np.zeros(int(duration * SR), dtype=np.float32)
        sr = SR
    else:
        raise ValueError(f"Unknown style '{style}'. Available: lofi, silent")

    if output_path:
        import soundfile as sf
        sf.write(output_path, audio, sr)

    return audio, sr
