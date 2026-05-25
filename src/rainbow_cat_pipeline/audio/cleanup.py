"""Audio cleanup pipeline for GPT-SoVITS — reference preprocessing + output post-processing."""

import numpy as np
import soundfile as sf
import noisereduce as nr
import pyloudnorm as pyln
from scipy import signal


def clean_reference(in_path, out_path, target_sr=44100):
    """Phase A: Clean reference audio for better TTS cloning quality.

    Steps:
    1. Resample to target_sr
    2. Spectral noise gating (stationary noise removal)
    3. Trim leading/trailing silence
    4. Loudness normalization (-23 LUFS for speech)
    5. Gentle high-frequency rolloff at 14kHz
    """
    audio, sr = sf.read(in_path)
    if audio.ndim > 1:
        audio = audio.mean(axis=1)

    if sr != target_sr:
        duration = len(audio) / sr
        new_len = int(duration * target_sr)
        audio = signal.resample(audio, new_len)
        sr = target_sr

    noise_sample_len = int(0.5 * sr)
    noise_clip = audio[:noise_sample_len]
    noise_rms = (noise_clip**2).mean()**0.5
    signal_rms = (audio**2).mean()**0.5
    if noise_rms < signal_rms * 0.3:
        audio = nr.reduce_noise(
            y=audio, sr=sr, y_noise=noise_clip,
            stationary=True, prop_decrease=0.95,
            n_fft=2048, hop_length=512,
        )
    else:
        audio = nr.reduce_noise(
            y=audio, sr=sr, stationary=True, prop_decrease=0.90,
            n_fft=2048, hop_length=512,
        )

    audio = _trim_silence(audio, sr, threshold_db=-40, min_silence=0.05)

    meter = pyln.Meter(sr)
    loudness = meter.integrated_loudness(audio)
    audio = pyln.normalize.loudness(audio, loudness, -23.0)

    sos = signal.butter(4, 14000, btype='lowpass', fs=sr, output='sos')
    audio = signal.sosfilt(sos, audio)

    peak = abs(audio).max()
    if peak > 0.89:
        audio = audio / peak * 0.89

    sf.write(out_path, audio, sr)
    return out_path


def clean_output(in_path, out_path):
    """Phase B: Post-process TTS output to remove artifacts and electrical noise.

    Steps:
    1. DC offset removal
    2. Two-pass noise reduction (stationary + high-freq spectral)
    3. De-essing (dynamic EQ around 4-10kHz)
    4. Steep high-cut at 10kHz to kill electrical hiss
    5. Loudness normalization (-20 LUFS)
    6. Soft clip + fade edges
    """
    audio, sr = sf.read(in_path)
    if audio.ndim > 1:
        audio = audio.mean(axis=1)

    audio = audio - audio.mean()

    audio = nr.reduce_noise(
        y=audio, sr=sr, stationary=True, prop_decrease=0.92,
        n_fft=2048, hop_length=512,
    )

    sos_hiss = signal.butter(4, 8000, btype='highpass', fs=sr, output='sos')
    hiss_band = signal.sosfilt(sos_hiss, audio)
    hiss_rms = (hiss_band**2).mean()**0.5
    full_rms = (audio**2).mean()**0.5
    if hiss_rms > full_rms * 0.05:
        audio = nr.reduce_noise(
            y=audio, sr=sr, stationary=False, prop_decrease=0.90,
            n_fft=1024, hop_length=256,
            freq_mask_smooth_hz=500, time_mask_smooth_ms=50,
        )

    sos_band = signal.butter(4, [4000, 10000], btype='bandpass', fs=sr, output='sos')
    sibilant = signal.sosfilt(sos_band, audio)
    sib_rms = (sibilant**2).mean()**0.5
    if sib_rms > full_rms * 0.25:
        sos_deess = signal.butter(2, [5000, 9000], btype='bandstop', fs=sr, output='sos')
        audio = signal.sosfilt(sos_deess, audio)

    sos_lp = signal.butter(8, 10000, btype='lowpass', fs=sr, output='sos')
    audio = signal.sosfilt(sos_lp, audio)

    audio = _compress_dynamic_range(audio, sr, threshold_db=-16, ratio=4.0,
                                     attack_ms=3, release_ms=60, makeup_db=3)

    meter = pyln.Meter(sr)
    loudness = meter.integrated_loudness(audio)
    audio = pyln.normalize.loudness(audio, loudness, -20.0)

    audio = np.tanh(audio * 1.2) / 1.2
    peak = abs(audio).max()
    if peak > 0.95:
        audio = audio / peak * 0.95

    fade_len = int(0.005 * sr)
    fade_in = np.linspace(0, 1, fade_len)
    fade_out = np.linspace(1, 0, fade_len)
    audio[:fade_len] *= fade_in
    audio[-fade_len:] *= fade_out

    sf.write(out_path, audio, sr)
    return out_path


def _compress_dynamic_range(audio, sr, threshold_db=-16, ratio=4.0,
                            attack_ms=3, release_ms=60, makeup_db=3):
    """RMS-based downward compressor for TTS output consistency."""
    rms_all = (audio**2).mean()**0.5
    if rms_all < 1e-8:
        return audio

    threshold_lin = 10**(threshold_db / 20)
    frame_len = int(0.010 * sr)
    hop = frame_len // 4

    n_frames = (len(audio) - frame_len) // hop + 1
    if n_frames < 2:
        return audio

    attack_coef = np.exp(-1.0 / (attack_ms / 1000 * sr / hop))
    release_coef = np.exp(-1.0 / (release_ms / 1000 * sr / hop))

    gain_env = np.ones(len(audio), dtype=np.float32)
    prev_gain_db = 0.0

    for i in range(n_frames):
        start = i * hop
        chunk = audio[start:start + frame_len]
        rms = (chunk**2).mean()**0.5

        if rms > threshold_lin:
            over_db = 20 * np.log10(max(rms, 1e-8) / threshold_lin)
            reduction_db = over_db * (1.0 - 1.0 / ratio)
        else:
            reduction_db = 0.0

        if reduction_db > prev_gain_db:
            coef = attack_coef
        else:
            coef = release_coef
        gain_db = coef * prev_gain_db + (1 - coef) * reduction_db
        prev_gain_db = gain_db

        gain_lin = 10**(-gain_db / 20)
        end = min(start + frame_len, len(audio))
        gain_env[start:end] = gain_lin

    makeup_gain = 10**(makeup_db / 20)
    audio = audio * gain_env * makeup_gain
    return audio


def _trim_silence(audio, sr, threshold_db=-40, min_silence=0.05):
    """Trim leading and trailing silence."""
    frame_len = int(0.02 * sr)
    hop = frame_len // 2
    rms = np.array([
        (audio[i:i+frame_len]**2).mean()**0.5
        for i in range(0, len(audio) - frame_len, hop)
    ])
    threshold = 10**(threshold_db / 20)
    active = rms > threshold

    active_idx = np.where(active)[0]
    if len(active_idx) == 0:
        return audio

    start_frame = max(0, active_idx[0] - int(min_silence * sr / hop))
    end_frame = min(len(rms), active_idx[-1] + int(min_silence * sr / hop))

    start = start_frame * hop
    end = min(len(audio), end_frame * hop + frame_len)
    return audio[start:end]
