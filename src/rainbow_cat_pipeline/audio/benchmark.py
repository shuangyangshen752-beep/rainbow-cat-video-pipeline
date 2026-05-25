"""Audio quality benchmark for TTS voiceover.

Compares generated speech against a golden reference on four dimensions:
  - Spectral similarity (FFT correlation across 3 bands)
  - Loudness consistency (LUFS + short-term variance + LRA)
  - High-frequency hiss (energy above 10kHz)
  - Peak / clipping safety

Usage:
  from rainbow_cat_pipeline.audio import run_benchmark
  result = run_benchmark("test.wav", "golden.wav")
"""

import numpy as np
import soundfile as sf
import pyloudnorm as pyln
from scipy import signal
import os

DEFAULT_THRESHOLDS = {
    "spectral_corr": 0.80,
    "lufs_deviation": 4.0,
    "lra_deviation": 6.0,
    "hiss_ratio_max": 0.04,
    "peak_max_dbfs": -0.3,
}


def load_golden_reference(golden_path):
    """Load the golden reference WAV. Returns (audio, sr)."""
    audio, sr = sf.read(golden_path)
    if audio.ndim > 1:
        audio = audio.mean(axis=1)
    return audio.astype(np.float32), sr


def compute_spectral_similarity(test_audio, test_sr, ref_audio, ref_sr):
    """Compare frequency distributions via Welch PSD correlation."""
    if test_sr != ref_sr:
        from scipy.signal import resample as _resample
        test_audio = _resample(test_audio, int(len(test_audio) / test_sr * ref_sr))

    min_len = min(len(test_audio), len(ref_audio))
    test_audio = test_audio[:min_len]
    ref_audio = ref_audio[:min_len]

    nperseg = min(2048, min_len // 4)
    if nperseg < 64:
        return {"correlation": 0.0, "low_band_corr": 0.0,
                "mid_band_corr": 0.0, "high_band_corr": 0.0, "error": "too_short"}

    f_test, psd_test = signal.welch(test_audio, ref_sr, nperseg=nperseg)
    f_ref, psd_ref = signal.welch(ref_audio, ref_sr, nperseg=nperseg)

    psd_test_norm = psd_test / (np.sqrt(np.sum(psd_test**2)) + 1e-10)
    psd_ref_norm = psd_ref / (np.sqrt(np.sum(psd_ref**2)) + 1e-10)

    def band_corr(lo, hi):
        mask = (f_test >= lo) & (f_test <= hi)
        if mask.sum() < 3:
            return 0.0
        a, b = psd_test_norm[mask], psd_ref_norm[mask]
        return float(np.corrcoef(a, b)[0, 1]) if a.std() > 1e-10 and b.std() > 1e-10 else 0.0

    overall = band_corr(80, 10000)

    return {
        "correlation": max(0.0, overall),
        "low_band_corr": band_corr(80, 500),
        "mid_band_corr": band_corr(500, 4000),
        "high_band_corr": band_corr(4000, 10000),
    }


def measure_loudness(audio, sr):
    """Measure integrated LUFS, short-term range, and LRA."""
    meter = pyln.Meter(sr)
    integrated = meter.integrated_loudness(audio)

    hop = int(0.05 * sr)
    win = int(0.1 * sr)
    gate_linear = 10**(-50.0 / 20)
    st_lufs = []
    for i in range(0, len(audio) - win, hop):
        chunk = audio[i:i+win]
        rms = (chunk**2).mean()**0.5
        if rms > gate_linear:
            st_lufs.append(-0.691 + 20 * np.log10(rms))

    st_min = float(np.min(st_lufs)) if st_lufs else -100.0
    st_max = float(np.max(st_lufs)) if st_lufs else 0.0
    lra = st_max - st_min

    return {
        "integrated_lufs": round(float(integrated), 1),
        "short_term_min_lufs": round(st_min, 1),
        "short_term_max_lufs": round(st_max, 1),
        "lra": round(lra, 1),
    }


def detect_hiss(audio, sr):
    """Measure energy above 10kHz relative to total."""
    if sr < 22050:
        return {"hiss_ratio": 0.0, "hiss_energy_db": -100.0, "is_clean": True}

    sos = signal.butter(6, 10000, btype='highpass', fs=sr, output='sos')
    hiss = signal.sosfilt(sos, audio)
    total_rms = (audio**2).mean()**0.5
    hiss_rms = (hiss**2).mean()**0.5

    if total_rms < 1e-8:
        ratio = 0.0
    else:
        ratio = float(hiss_rms / total_rms)

    energy_db = 20 * np.log10(hiss_rms + 1e-10)

    return {
        "hiss_ratio": round(ratio, 4),
        "hiss_energy_db": round(float(energy_db), 1),
        "is_clean": ratio < DEFAULT_THRESHOLDS["hiss_ratio_max"],
    }


def check_peaks(audio):
    """Check for clipping and measure headroom."""
    peak = float(np.max(np.abs(audio)))
    peak_db = 20 * np.log10(peak + 1e-10)
    clips = int(np.sum(np.abs(audio) >= 0.995))

    return {
        "peak_db": round(peak_db, 1),
        "is_clipping": clips > 0,
        "clip_count": clips,
        "headroom_db": round(-peak_db, 1),
    }


def run_benchmark(test_path, golden_path, thresholds=None):
    """Run all quality checks against a golden reference.

    Args:
        test_path: Path to the TTS output WAV to evaluate.
        golden_path: Path to the golden reference WAV (REQUIRED — no default).
        thresholds: Optional dict overriding DEFAULT_THRESHOLDS.

    Returns:
        dict with passed, overall_score, checks detail.
    """
    thresholds = thresholds or DEFAULT_THRESHOLDS

    if not os.path.exists(test_path):
        return {"passed": False, "error": f"test not found: {test_path}", "overall_score": 0}
    if not os.path.exists(golden_path):
        return {"passed": False, "error": f"golden not found: {golden_path}", "overall_score": 0}

    test_audio, test_sr = sf.read(test_path)
    ref_audio, ref_sr = sf.read(golden_path)
    if test_audio.ndim > 1: test_audio = test_audio.mean(axis=1)
    if ref_audio.ndim > 1: ref_audio = ref_audio.mean(axis=1)
    test_audio = test_audio.astype(np.float32)
    ref_audio = ref_audio.astype(np.float32)

    spectral = compute_spectral_similarity(test_audio, test_sr, ref_audio, ref_sr)
    spec_pass = spectral["correlation"] >= thresholds["spectral_corr"]

    loudness_test = measure_loudness(test_audio, test_sr)
    loudness_ref = measure_loudness(ref_audio, ref_sr)
    lufs_delta = abs(loudness_test["integrated_lufs"] - loudness_ref["integrated_lufs"])
    lra_delta = abs(loudness_test["lra"] - loudness_ref["lra"])
    lufs_ok = lufs_delta <= thresholds["lufs_deviation"]
    lra_ok = lra_delta <= thresholds["lra_deviation"]
    loudness_pass = lufs_ok and lra_ok

    hiss = detect_hiss(test_audio, test_sr)
    hiss_pass = hiss["is_clean"]

    peaks = check_peaks(test_audio)
    peaks_pass = peaks["peak_db"] <= thresholds["peak_max_dbfs"]

    score = 0.0
    if spec_pass: score += 35
    else: score += 35 * max(0.0, spectral["correlation"] / thresholds["spectral_corr"])
    if loudness_pass: score += 30
    else:
        lufs_score = 15 * max(0.0, 1.0 - lufs_delta / (thresholds["lufs_deviation"] * 2))
        lra_score = 15 * max(0.0, 1.0 - lra_delta / (thresholds["lra_deviation"] * 2))
        score += lufs_score + lra_score
    if hiss_pass: score += 20
    else: score += 20 * max(0.0, 1.0 - hiss["hiss_ratio"] / thresholds["hiss_ratio_max"])
    if peaks_pass: score += 15
    else: score += 15 * max(0.0, 0.5 - peaks["peak_db"])

    all_pass = spec_pass and loudness_pass and hiss_pass and peaks_pass

    result = {
        "passed": all_pass,
        "overall_score": round(min(score, 100)),
        "checks": {
            "spectral": {"passed": spec_pass, **spectral,
                         "threshold": thresholds["spectral_corr"]},
            "loudness": {"passed": loudness_pass, "test": loudness_test,
                         "reference": loudness_ref,
                         "thresholds": {"lufs_deviation": thresholds["lufs_deviation"],
                                        "lra_deviation": thresholds["lra_deviation"]}},
            "hiss": {"passed": hiss_pass, **hiss,
                     "threshold": thresholds["hiss_ratio_max"]},
            "peaks": {"passed": peaks_pass, **peaks,
                      "threshold_dbfs": thresholds["peak_max_dbfs"]},
        },
    }

    _print_report(result)
    return result


def _print_report(result):
    if "error" in result:
        print(f"\n[AUDIO BENCHMARK] ERROR: {result['error']}")
        return

    score = result["overall_score"]
    emoji = "PASS" if result["passed"] else "WARN"
    print(f"\n{'='*60}")
    print(f"[AUDIO BENCHMARK] Score: {score}/100  [{emoji}]")
    print(f"{'='*60}")

    s = result["checks"]["spectral"]
    print(f"  Spectral:  corr={s['correlation']:.3f} (thresh={s['threshold']:.2f}) "
          f"[{'OK' if s['passed'] else 'LOW'}]")
    print(f"    Low(80-500): {s['low_band_corr']:.3f}  "
          f"Mid(500-4k): {s['mid_band_corr']:.3f}  "
          f"High(4k-10k): {s['high_band_corr']:.3f}")

    l = result["checks"]["loudness"]
    lt, lr = l["test"], l["reference"]
    t = l["thresholds"]
    print(f"  Loudness:  test={lt['integrated_lufs']} LUFS  "
          f"ref={lr['integrated_lufs']} LUFS  "
          f"delta={abs(lt['integrated_lufs']-lr['integrated_lufs']):.1f}/{t['lufs_deviation']} LU  "
          f"LRA={lt['lra']} LU (ref={lr['lra']})  "
          f"[{'OK' if l['passed'] else 'FAIL'}]")
    print(f"    Short-term: {lt['short_term_min_lufs']} ~ {lt['short_term_max_lufs']} LUFS")

    h = result["checks"]["hiss"]
    print(f"  Hiss:      ratio={h['hiss_ratio']:.4f} ({h['hiss_energy_db']:.1f} dB) "
          f"[{'CLEAN' if h['passed'] else 'NOISY'}]")

    p = result["checks"]["peaks"]
    print(f"  Peaks:     {p['peak_db']:.1f} dBFS  clips={p['clip_count']}  "
          f"[{'OK' if p['passed'] else 'HOT'}]")
    print(f"{'='*60}\n")
