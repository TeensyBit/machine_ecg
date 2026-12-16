"""Reference implementation of the 19 machine_ecg features (BUILD_PLAN section 2.8).

Pure numpy, frame based, so it can be ported 1:1 to C on the ESP32-S3.
Inputs are RAW COUNTS exactly as the firmware sees them:
  vib_counts : int16  (N,3)  MPU-6050 +-4 g, 8192 LSB/g, gravity included
  mic_counts : int32  (M,)   ICS-43434 24-bit two's complement, FS = 2**23
  cur_counts : int    (K,)   ESP32-S3 ADC1 12-bit, 0..3.1 V full scale
  t_motor_c, t_die_c : float  DS18B20 and MPU-6050 die temperature (deg C)

Clarification (spec silent): band powers integrate the one-sided PSD with
fractional bin overlap (the exact integral of the piecewise-constant PSD over
[lo, hi]); a plain "bins whose centre is inside" rule jitters by one bin when
rot_hz wanders by 0.1 Hz.  Band edges: bins are centred on k*df, width df.
"""
import numpy as np

FEATURE_NAMES = [
    "vib_rms_g", "vib_peak_g", "vib_crest", "vib_kurt", "rot_hz", "vib_1x_g",
    "vib_2x_g", "vib_hf_g", "snd_rms_dbfs", "snd_lo_db", "snd_mid_db",
    "snd_hi_db", "snd_centroid_hz", "snd_bpf_db", "cur_rms_a", "cur_thd",
    "cur_crest", "temp_motor_c", "temp_rise_c",
]
NFEAT = len(FEATURE_NAMES)
IDX = {n: i for i, n in enumerate(FEATURE_NAMES)}
ROT_IDX = IDX["rot_hz"]
SCORED = [i for i in range(NFEAT) if i != ROT_IDX]   # 18 scored features

# acquisition constants (section 2.8)
FS_VIB, FS_MIC, FS_CUR = 1000.0, 16000.0, 4000.0
VIB_LSB_PER_G = 8192.0            # +-4 g, 16 bit
MIC_FS = float(2 ** 23)
ADC_FS_V, ADC_MAX = 3.1, 4095.0   # ATTEN 12 dB, ~0..3.1 V
CT_RATIO, BURDEN_OHM = 2000.0, 2200.0
N_BLADES = 3
MAINS_HZ = 50.0
NPER_VIB, NPER_MIC, NPER_CUR = 1024, 1024, 4096


def _hann(n):
    return 0.5 - 0.5 * np.cos(2.0 * np.pi * np.arange(n) / n)


def welch_psd(x, fs, nper, step):
    """One-sided Welch PSD (units^2/Hz), Hann window. x shape (n,) or (n,ch)."""
    x = np.asarray(x, dtype=np.float64)
    if x.ndim == 1:
        x = x[:, None]
    w = _hann(nper)
    starts = range(0, x.shape[0] - nper + 1, step)
    acc = 0.0
    cnt = 0
    for s in starts:
        seg = x[s:s + nper] * w[:, None]
        X = np.fft.rfft(seg, axis=0)
        acc = acc + (X.real ** 2 + X.imag ** 2)
        cnt += 1
    psd = acc / cnt / (fs * np.sum(w * w))
    psd[1:-1] *= 2.0
    f = np.fft.rfftfreq(nper, 1.0 / fs)
    return f, psd


def band_weights(f, lo, hi):
    df = f[1] - f[0]
    left = np.maximum(lo, f - df / 2)
    right = np.minimum(hi, f + df / 2)
    return np.clip(right - left, 0.0, df) / df


def band_power(f, psd, lo, hi):
    """Integral of the PSD over [lo, hi] (units^2)."""
    df = f[1] - f[0]
    wgt = band_weights(f, lo, hi)
    if psd.ndim == 1:
        return float(np.sum(psd * wgt) * df)
    return np.sum(psd * wgt[:, None], axis=0) * df


def _db10(p):
    return 10.0 * np.log10(max(p, 1e-30))


def vib_features(vib_counts):
    g = np.asarray(vib_counts, dtype=np.float64) / VIB_LSB_PER_G
    ac = g - g.mean(axis=0, keepdims=True)
    var = ac.var(axis=0)
    rms = float(np.sqrt(var.sum()))
    mag = np.sqrt((ac ** 2).sum(axis=1))
    peak = float(mag.max())
    crest = peak / max(rms, 1e-12)
    ax = int(np.argmax(var))
    a = ac[:, ax]
    m2 = np.mean(a ** 2)
    kurt = float(np.mean(a ** 4) / max(m2 ** 2, 1e-24))
    f, psd = welch_psd(ac, FS_VIB, NPER_VIB, NPER_VIB // 2)
    ps = psd.sum(axis=1)
    sel = np.where((f >= 10.0) & (f <= 30.0))[0]
    k = sel[np.argmax(ps[sel])]
    y0, y1, y2 = ps[k - 1], ps[k], ps[k + 1]
    den = y0 - 2 * y1 + y2
    delta = 0.5 * (y0 - y2) / den if den != 0 else 0.0
    delta = float(np.clip(delta, -0.5, 0.5))
    rot = float(f[k] + delta * (f[1] - f[0]))
    f1 = np.sqrt(band_power(f, ps, rot - 1.5, rot + 1.5))
    f2 = np.sqrt(band_power(f, ps, 2 * rot - 1.5, 2 * rot + 1.5))
    hf = np.sqrt(band_power(f, ps, 120.0, 450.0))
    return rms, peak, crest, kurt, rot, float(f1), float(f2), float(hf)


def snd_features(mic_counts, rot_hz):
    x = np.asarray(mic_counts, dtype=np.float64) / MIC_FS
    rms = float(np.sqrt(np.mean((x - x.mean()) ** 2)))
    f, psd = welch_psd(x - x.mean(), FS_MIC, NPER_MIC, NPER_MIC)
    p = psd[:, 0]
    lo = _db10(band_power(f, p, 50, 300))
    mid = _db10(band_power(f, p, 300, 2000))
    hi = _db10(band_power(f, p, 2000, 8000))
    wgt = band_weights(f, 50.0, 8000.0)
    cen = float(np.sum(f * p * wgt) / max(np.sum(p * wgt), 1e-30))
    fb = N_BLADES * rot_hz
    bpf = _db10(band_power(f, p, fb - 2.0, fb + 2.0))
    return 20.0 * np.log10(max(rms, 1e-12)), lo, mid, hi, cen, bpf


def cur_features(cur_counts):
    v = np.asarray(cur_counts, dtype=np.float64) * (ADC_FS_V / ADC_MAX)
    ac = v - v.mean()
    vrms = float(np.sqrt(np.mean(ac ** 2)))
    rms_a = vrms * (CT_RATIO / BURDEN_OHM)
    crest = float(np.max(np.abs(ac)) / max(vrms, 1e-12))
    X = np.fft.rfft(ac * _hann(len(ac)))
    P = X.real ** 2 + X.imag ** 2
    df = FS_CUR / len(ac)

    def H(h):
        k0 = int(round(h * MAINS_HZ / df))
        return np.sqrt(P[k0 - 1:k0 + 2].sum())
    h1 = H(1)
    thd = float(np.sqrt(H(3) ** 2 + H(5) ** 2 + H(7) ** 2) / max(h1, 1e-12))
    return rms_a, thd, crest


def compute_features(vib_counts, mic_counts, cur_counts, t_motor_c, t_die_c):
    """Return the 19-vector in FEATURE_NAMES order (float64)."""
    rms, peak, crest, kurt, rot, f1, f2, hf = vib_features(vib_counts)
    srms, lo, mid, hi, cen, bpf = snd_features(mic_counts, rot)
    crms, thd, ccrest = cur_features(cur_counts)
    return np.array([rms, peak, crest, kurt, rot, f1, f2, hf, srms, lo, mid, hi,
                     cen, bpf, crms, thd, ccrest, t_motor_c, t_motor_c - t_die_c])
