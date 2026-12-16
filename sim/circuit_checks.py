"""Analytic circuit sanity checks (Python only; SPICE is in spice/run_spice.py).  Writes sim/out/circuit_checks.json."""
import json, math, os
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))

def ct_frontend():
    ratio, rb, vbias, vfs = 2000.0, 2200.0, 1.65, 3.1
    lsb = vfs / 4095.0
    rows = []
    for irms in (0.05, 0.1, 0.25, 0.3, 0.4, 0.9, 0.93, 1.2):
        vpk = irms * math.sqrt(2) / ratio * rb
        rows.append(dict(i_rms_A=irms, v_rms=irms / ratio * rb, v_pk=vpk, v_hi=vbias + vpk, v_lo=vbias - vpk,
                         ok_0p15_3p10=bool(vbias - vpk >= 0.15 and vbias + vpk <= 3.10), counts_pk=vpk / lsb))
    full_scale_rms = (min(vbias - 0.0, vfs - vbias) / math.sqrt(2)) * ratio / rb   # to rails of ADC range
    headroom_rms = (min(vbias - 0.15, 3.10 - vbias) / math.sqrt(2)) * ratio / rb
    # quantisation: 1 LSB in primary amps; resolution of cur_rms for 0.25 A with 2 LSB noise & 4096 samples
    lsb_primary_A = lsb / rb * ratio
    rms_lsb_noise = 2.0 * lsb
    # amplitude resolution for 4096-sample rms with additive noise: sigma_rms ~ n/sqrt(2N) *(n/ v_rms)
    v_rms = 0.25 / ratio * rb
    rms_noise_est = math.sqrt(v_rms ** 2 + rms_lsb_noise ** 2) - v_rms
    # open burden: CT clamp 7.5 V, series R4 10k, ESD diodes at 3.3+0.6 / -0.6 V
    i_open = (vbias + 7.5 - (3.3 + 0.6)) / 10e3
    # ADC input: source resistance and sampling-cap settling (5 pF; settle to 1/2 LSB needs ~9 tau)
    r_src = 10e3 + (2.2e3 * 1e9 / (2.2e3 + 1e9)) * 0 + 2.2e3   # R4 + burden seen through the CT
    tau = r_src * 5e-12
    # VMID divider
    r_th = 5e3; c = 11e-6
    t1pct = -math.log(0.01) * r_th * c
    # mains-induced: bias error 1 % divider tolerance -> mid-code shift (harmless: DC removed in firmware)
    return dict(rows=rows, adc_lsb_mV=lsb * 1e3, lsb_primary_mA=lsb_primary_A * 1e3, headroom_to_0p15_3p10_rms_A=headroom_rms,
                full_scale_to_rails_rms_A=full_scale_rms, noise_2lsb_added_to_0p25A_mA=rms_noise_est / rb * ratio * 1e3,
                open_burden_gpio_mA=i_open * 1e3, open_burden_ok=bool(i_open < 1e-3),
                adc_source_R_ohm=r_src, adc_tau_ns=tau * 1e9,
                note_adc="12 kohm source into the ESP32 SAR sampling cap: acceptable at 4 kS/s (settling tau ~%.0f ns vs us-scale sample time); gain error is small." % (tau * 1e9),
                vmid_settle_1pct_s=t1pct, vmid_settle_ok_lt_0p3s=bool(t1pct < 0.3),
                vmid_settle_with_pm20pct_C_s=-math.log(0.01) * r_th * c * 1.2)

def i2c_i2s():
    out = {}
    # I2C 400 kHz: bytes per window and bus occupancy
    fs, bytes_per = 1000, 6
    fifo_B = 1024
    read_every = 0.050
    fifo_fill_ms = fifo_B / bytes_per / fs * 1e3
    n_per_read = int(fs * read_every)
    bits = lambda nbytes: (nbytes + 2) * 9 + 20                   # +addr/reg bytes, ack, start/stop overhead
    t_read = bits(n_per_read * bytes_per) / 400e3
    occ_mpu = t_read / read_every
    oled = (1024 + 16) * 9 / 400e3 * 1.0                          # full-frame refresh time
    out["i2c"] = dict(fifo_fill_ms=fifo_fill_ms, fifo_read_every_ms=read_every * 1e3,
                      fifo_margin_x=fifo_fill_ms / (read_every * 1e3), bytes_per_read=n_per_read * bytes_per,
                      read_time_ms=t_read * 1e3, bus_occupancy_mpu_pct=occ_mpu * 100,
                      oled_full_refresh_ms=oled * 1e3, oled_1hz_occupancy_pct=oled * 1e2,
                      total_occupancy_pct=(occ_mpu + oled) * 100)
    # I2C rise time vs pull-up (Cb 100 pF assumed) and sink current
    rises = []
    for rp, label in ((4700, "GY-521 only (4.7k)"), (2350, "GY-521 + OLED (4.7k||4.7k)"), (1600, "all modules in parallel (~1.6k)")):
        tr = 0.8473 * rp * 100e-12
        rises.append(dict(case=label, rp_ohm=rp, rise_ns=tr * 1e9, ok_fast_mode_lt_300ns=bool(tr < 300e-9), sink_mA=3.3 / rp * 1e3, ok_sink_lt_3mA=bool(3.3 / rp < 3e-3)))
    out["i2c_rise"] = rises
    # I2S clock: 16 kHz, 64 bits/frame -> 1.024 MHz; ESP32-S3 divider from 160 MHz with fractional (N + b/a)
    bclk = 64 * 16000.0
    best = None
    for a in range(1, 64):
        for b in range(0, a):
            for N in (156,):
                f = 160e6 / (N + b / a)
                err = abs(f - bclk)
                if best is None or err < best[0]:
                    best = (err, N, b, a, f)
    out["i2s"] = dict(bclk_hz=bclk, sck_period_ns=1e9 / bclk, ds_range_ns=[303, 2500], sck_ok=bool(303 <= 1e9 / bclk <= 2500),
                      divider=dict(N=best[1], b=best[2], a=best[3]), achieved_bclk_hz=best[4], fs_error_ppm=best[0] / bclk * 1e6,
                      mic_startup_ms=20, fs_range_khz=[6.25, 51.6], data_rate_kBps=16000 * 4 / 1e3)
    # SPI SD logging rate
    row = 4 + 19 * 9 + 18 * 8                                      # bytes/CSV row, rough
    out["sd"] = dict(row_bytes=row, bytes_per_day=row * 8640, MB_per_day=row * 8640 / 1e6, days_per_4GB=4e9 / (row * 8640))
    # ADC1 8 kHz continuous
    out["adc"] = dict(fs_total=8000, per_channel=4000, nyquist_per_ch=2000, h7_hz=350, ok=True)
    return out

def main():
    res = dict(ct=ct_frontend(), buses=i2c_i2s())
    json.dump(res, open(os.path.join(HERE, "out", "circuit_checks.json"), "w"), indent=1)
    return res

if __name__ == "__main__":
    print(json.dumps(main(), indent=1)[:3500])
