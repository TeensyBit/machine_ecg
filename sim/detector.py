"""machine_ecg detector (BUILD_PLAN section 2.8) -- implemented once, firmware mirrors it.

update(x) takes the 19-feature vector of one 10 s window and returns an Output.
States: LEARNING / OK / DRIFT / ALERT, IDLE overlays (window skipped).

Clarifications where the spec is silent (all recorded in sim/README.md):
 * baseline frozen after LEARN_WINDOWS (histograms stop updating);
 * IDLE windows are skipped entirely (no learning, no scoring, no ring updates);
 * rot_hz baseline floor 0.05 Hz (only used to size its histogram range);
 * slope/t-stat need >= 6 ring samples; DRIFT flag held between slope samples;
 * TTL is reported only for features meeting the DRIFT cond-2 prerequisites;
 * mode change: ALERT counting and DRIFT are inhibited from the first window with
   |rot-m_rot| > 1.5 Hz (otherwise ALERT would fire before the 6-window banner);
   EWMA/slope are frozen while the banner is active.
 * DEVIATION 2: temp_range_floor_c = 1.0 C sizes the histogram RANGE of the two temperature
   features (the scale floor stays 0.2 C).  Spec-literal (0) clips 46 % of temp_motor samples
   because the 1 h exact buffer cannot see the +-3 C diurnal swing -> MAD collapses -> false DRIFT.
 * DEVIATION 1: idle_vib_g default 0.015 g, not 0.005 g.  The MPU-6050 noise floor of
   the 3-axis vib_rms is ~0.011 g, so the specified 0.005 g can never be met.
"""
from collections import deque
from dataclasses import dataclass, field, replace
import numpy as np
from features import FEATURE_NAMES, IDX, NFEAT, ROT_IDX, SCORED

LEARNING, OK, DRIFT, ALERT, IDLE = "LEARNING", "OK", "DRIFT", "ALERT", "IDLE"
STATE_CODE = {LEARNING: 0, OK: 1, DRIFT: 2, ALERT: 3, IDLE: 4}

HINT = {}
for _n in FEATURE_NAMES:
    HINT[_n] = None
for _n in ("vib_rms_g", "vib_peak_g", "vib_1x_g"):
    HINT[_n] = "imbalance"
for _n in ("vib_2x_g", "vib_kurt", "vib_crest"):
    HINT[_n] = "looseness"
for _n in ("vib_hf_g", "snd_hi_db"):
    HINT[_n] = "bearing/rub"
for _n in ("cur_rms_a", "cur_thd", "cur_crest"):
    HINT[_n] = "load/electrical"
for _n in ("temp_motor_c", "temp_rise_c"):
    HINT[_n] = "overheating/airflow"
for _n in ("snd_rms_dbfs", "snd_lo_db", "snd_mid_db", "snd_bpf_db", "snd_centroid_hz"):
    HINT[_n] = "airflow/blade"   # spec lists lo/mid/bpf; rms+centroid assigned here (silent)
HINT["vib_rms_g"] = "imbalance"  # spec lists only vib_1x; total vib rms follows 1x (silent)
HINT["vib_peak_g"] = "looseness"  # peak behaves like crest (silent)


def _floors(m):
    f = np.zeros(NFEAT)
    for n in ("vib_rms_g", "vib_peak_g", "vib_1x_g", "vib_2x_g", "vib_hf_g"):
        f[IDX[n]] = 0.002
    for n in ("snd_rms_dbfs", "snd_lo_db", "snd_mid_db", "snd_hi_db", "snd_bpf_db"):
        f[IDX[n]] = 0.5
    f[IDX["snd_centroid_hz"]] = 20.0
    f[IDX["cur_rms_a"]] = 0.005
    f[IDX["cur_thd"]] = 0.005
    f[IDX["temp_motor_c"]] = f[IDX["temp_rise_c"]] = 0.2
    f[ROT_IDX] = 0.05
    for n in ("vib_crest", "vib_kurt", "cur_crest"):
        f[IDX[n]] = 0.05 * abs(m[IDX[n]])
    return f


@dataclass
class DetectorConfig:
    win_s: float = 10.0
    learn_windows: int = 25920
    exact_windows: int = 360
    hist_bins: int = 512
    hist_span: float = 12.0
    idle_cur_a: float = 0.03
    idle_vib_g: float = 0.015          # spec: 0.005 (see DEVIATION above)
    z_alert: float = 6.0
    alert_n: int = 3
    alert_m: int = 4
    clear_n: int = 6
    clear_z: float = 4.0
    tau: float = 360.0
    slope_every: int = 60
    ring: int = 36
    drift_e_hi: float = 3.0
    drift_consec: int = 3
    drift_e_lo: float = 2.0
    drift_t: float = 3.0
    drift_ttl_h: float = 72.0
    health_win: int = 6
    mode_hz: float = 1.5
    mode_n: int = 6
    min_ring: int = 6
    z_clip_ewma: float = 0.0          # PROPOSED FIX (0 = spec-literal): clip |z| before the EWMA
    temp_range_floor_c: float = 1.0   # DEVIATION: histogram-range floor for temp features (spec: none)
    name: str = "production"

    @staticmethod
    def production():
        return DetectorConfig()

    @staticmethod
    def demo():
        return DetectorConfig(learn_windows=180, exact_windows=60, tau=30.0,
                              slope_every=6, drift_ttl_h=2.0, name="demo")

    def scaled(self, k):
        """Quick-iteration config for windows k times longer (--fast): counts shrink."""
        return replace(self, win_s=self.win_s * k, learn_windows=self.learn_windows // k,
                       exact_windows=max(self.exact_windows // k, 20), tau=self.tau / k,
                       slope_every=max(self.slope_every // k, 1), name=self.name + f"/x{k}")


@dataclass
class Output:
    state: str = LEARNING
    base: str = LEARNING
    health: int = 100
    top: int = -1
    ttl_h: float = np.nan
    ttl_feat: int = -1
    mode: bool = False
    idle: bool = False
    z: np.ndarray = None
    e: np.ndarray = None
    slope_tick: bool = False
    drift: bool = False
    alert: bool = False


class Detector:
    def __init__(self, cfg=None):
        self.cfg = cfg or DetectorConfig.production()
        c = self.cfg
        self.n_learn = 0
        self.buf = []
        self.hist = None
        self.lo = self.hi = None
        self.m = self.s = None
        self.learning = True
        self.lam = 1.0 - np.exp(-1.0 / c.tau)
        self.e = np.zeros(NFEAT)
        self.ring_buf = deque(maxlen=c.ring)
        self.k_post = 0
        self.consec = np.zeros(NFEAT, int)
        self.alert_hist = deque(maxlen=c.alert_m)
        self.alert_on = False
        self.clear_ct = 0
        self.drift_on = False
        self.ttl_h = np.nan
        self.ttl_feat = -1
        self.zr_hist = deque(maxlen=c.health_win)
        self.mode_ct = 0
        self.mask = np.array([i != ROT_IDX for i in range(NFEAT)])

    # ---------------------------------------------------------- baseline ---
    def _init_hist(self):
        c = self.cfg
        B = np.array(self.buf)
        m0 = np.median(B, axis=0)
        mad = np.median(np.abs(B - m0), axis=0)
        s0 = np.maximum(1.4826 * mad, _floors(m0))
        for n in ('temp_motor_c', 'temp_rise_c'):
            s0[IDX[n]] = max(s0[IDX[n]], c.temp_range_floor_c)
        s0 = np.maximum(s0, 1e-12)
        self.lo, self.hi = m0 - c.hist_span * s0, m0 + c.hist_span * s0
        self.hist = np.zeros((NFEAT, c.hist_bins))
        for x in B:
            self._hist_add(x)
        self.buf = []

    def _hist_add(self, x):
        nb = self.cfg.hist_bins
        idx = np.clip(np.floor((x - self.lo) / (self.hi - self.lo) * nb).astype(int), 0, nb - 1)
        self.hist[np.arange(NFEAT), idx] += 1

    def _finalise(self):
        c = self.cfg
        m = np.zeros(NFEAT); mad = np.zeros(NFEAT)
        for i in range(NFEAT):
            edges = np.linspace(self.lo[i], self.hi[i], c.hist_bins + 1)
            cdf = np.concatenate([[0.0], np.cumsum(self.hist[i]) / self.hist[i].sum()])
            F = lambda x: np.interp(x, edges, cdf, left=0.0, right=1.0)
            m[i] = np.interp(0.5, cdf + np.arange(len(cdf)) * 1e-12, edges)
            lo_r, hi_r = 0.0, edges[-1] - edges[0]
            for _ in range(50):
                r = 0.5 * (lo_r + hi_r)
                if F(m[i] + r) - F(m[i] - r) >= 0.5:
                    hi_r = r
                else:
                    lo_r = r
            mad[i] = hi_r
        self.m = m
        self.s = np.maximum(1.4826 * mad, _floors(m))
        self.mad = mad
        self.learning = False

    # ------------------------------------------------------------ update ---
    def update(self, x):
        c = self.cfg
        x = np.asarray(x, float)
        out = Output()
        if x[IDX["cur_rms_a"]] < c.idle_cur_a and x[IDX["vib_rms_g"]] < c.idle_vib_g:
            out.idle = True
            out.base = LEARNING if self.learning else self._base()
            out.state = IDLE
            return out
        if self.learning:
            self.n_learn += 1
            if self.hist is None:
                self.buf.append(x)
                if self.n_learn >= c.exact_windows:
                    self._init_hist()
            else:
                self._hist_add(x)
            if self.n_learn >= c.learn_windows:
                if self.hist is None:
                    self._init_hist()
                self._finalise()
            out.state = out.base = LEARNING
            return out
        z = np.zeros(NFEAT)
        z[self.mask] = ((x - self.m) / self.s)[self.mask]
        az = np.abs(z)
        # ---- mode change ----
        if abs(x[ROT_IDX] - self.m[ROT_IDX]) > c.mode_hz:
            self.mode_ct += 1
        else:
            self.mode_ct = 0
        suspect = self.mode_ct > 0
        out.mode = self.mode_ct >= c.mode_n
        # ---- ALERT persistence ----
        hit = bool(az.max() > c.z_alert) and not suspect
        self.alert_hist.append(hit)
        if not self.alert_on:
            if sum(self.alert_hist) >= c.alert_n:
                self.alert_on = True
                self.clear_ct = 0
        else:
            self.clear_ct = self.clear_ct + 1 if (az.max() < c.clear_z) else 0
            if self.clear_ct >= c.clear_n:
                self.alert_on = False
                self.alert_hist.clear()
        # ---- EWMA / slope / DRIFT ----
        if not out.mode and not suspect:
            zc = np.clip(z, -c.z_clip_ewma, c.z_clip_ewma) if c.z_clip_ewma > 0 else z
            self.e = self.lam * zc + (1 - self.lam) * self.e
            self.k_post += 1
            if self.k_post % c.slope_every == 0:
                self._slope_tick()
                out.slope_tick = True
        elif out.mode:
            self.drift_on = False
        # ---- health ----
        zs = np.sort(z[self.mask] ** 2)[-3:]
        self.zr_hist.append(np.sqrt(zs.mean()))
        zr = float(np.median(self.zr_hist))
        out.health = int(round(100.0 / (1.0 + (zr / 4.0) ** 2)))
        out.z, out.e = z, self.e.copy()
        out.drift, out.alert = self.drift_on, self.alert_on
        out.ttl_h, out.ttl_feat = self.ttl_h, self.ttl_feat
        base = ALERT if self.alert_on else (DRIFT if self.drift_on else OK)
        out.state = out.base = base
        ref = az if base in (ALERT, OK) else np.abs(self.e) * self.mask
        out.top = int(np.argmax(ref))
        return out

    def _base(self):
        return ALERT if self.alert_on else (DRIFT if self.drift_on else OK)

    def _slope_tick(self):
        c = self.cfg
        self.ring_buf.append(self.e.copy())
        ae = np.abs(self.e)
        self.consec = np.where((ae >= c.drift_e_hi) & self.mask, self.consec + 1, 0)
        cond1 = bool((self.consec >= c.drift_consec).any())
        n = len(self.ring_buf)
        cond2 = False
        self.ttl_h, self.ttl_feat = np.nan, -1
        if n >= c.min_ring:
            R = np.array(self.ring_buf)
            tt = np.arange(n) * (c.slope_every * c.win_s / 3600.0)
            tc = tt - tt.mean()
            sxx = (tc ** 2).sum()
            b = (tc[:, None] * (R - R.mean(0))).sum(0) / sxx
            res = R - R.mean(0) - np.outer(tc, b)
            se = np.sqrt((res ** 2).sum(0) / max(n - 2, 1) / sxx) + 1e-12
            tstat = b / se
            sg = np.sign(self.e)
            ok = (ae >= c.drift_e_lo) & (np.sign(b) == sg) & (np.abs(tstat) >= c.drift_t) & self.mask
            with np.errstate(divide="ignore", invalid="ignore"):
                ttl = np.where(ok, np.maximum((6.0 * sg - self.e) / b, 0.0), np.inf)
            cond2 = bool((ok & (ttl <= c.drift_ttl_h)).any())
            if ok.any() and np.isfinite(ttl).any():
                j = int(np.argmin(ttl))
                self.ttl_h, self.ttl_feat = float(ttl[j]), j
        self.drift_on = cond1 or cond2

    # ------------------------------------------------------------- misc ---
    def hint(self, i):
        return HINT.get(FEATURE_NAMES[i]) if i >= 0 else None

    def baseline(self):
        return self.m.copy(), self.s.copy()
