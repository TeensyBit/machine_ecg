"""Power budget of BUILD_PLAN 2.5 -> bar chart + LiPo runtime + LDO dissipation.  Synthetic arithmetic, no measurements."""
import json, os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
ROWS = [  # name, typical mA, peak mA
    ("ESP32-S3 (240 MHz, Wi-Fi, modem sleep)", 100, 340), ("MPU-6050 + GY-521", 5, 6),
    ("ICS-43434 mic", 0.5, 0.6), ("DS18B20 (converting)", 1, 1.5), ("MCP79412 RTC", 0.4, 0.4),
    ("SSD1306 OLED (50 % pixels)", 12, 25), ("microSD (write bursts)", 5, 100),
    ("Buzzer on", 0, 30), ("LED", 2, 5), ("VMID divider + pull-ups", 0.3, 2)]
PLAN_TYP, PLAN_PEAK, LDO_PEAK, LIPO_MAH = 165.0, 520.0, 900.0, 600.0

def main():
    typ = sum(r[1] for r in ROWS); peak = sum(r[2] for r in ROWS)
    res = dict(sum_typ_mA=typ, sum_peak_mA=peak, plan_typ_mA=PLAN_TYP, plan_peak_mA=PLAN_PEAK, ldo_limit_mA=LDO_PEAK,
               margin_peak_pct=100 * (1 - peak / LDO_PEAK), margin_plan_peak_pct=100 * (1 - PLAN_PEAK / LDO_PEAK),
               lipo_h_at_sum=LIPO_MAH / typ, lipo_h_at_plan=LIPO_MAH / PLAN_TYP,
               lipo_h_at_plan_85pct_usable=0.85 * LIPO_MAH / PLAN_TYP,
               ldo_dissipation_typ_W_from_5V=(5.0 - 3.3) * typ / 1e3, ldo_dissipation_peak_W_from_5V=(5.0 - 3.3) * peak / 1e3,
               note="The plan states typ ~165 mA; the listed rows sum to %.1f mA typ (plan is conservative). Peak rows sum to %.1f mA (all peaks simultaneous, worst case)." % (typ, peak))
    fig, ax = plt.subplots(1, 2, figsize=(14, 5.6), gridspec_kw=dict(width_ratios=[2.3, 1]))
    names = [r[0] for r in ROWS][::-1]; y = range(len(ROWS))
    ax[0].barh([i + 0.2 for i in y], [r[1] for r in ROWS][::-1], height=0.38, color="#2f6fdb", label="typical")
    ax[0].barh([i - 0.2 for i in y], [r[2] for r in ROWS][::-1], height=0.38, color="#e07b00", label="peak")
    ax[0].set_yticks(list(y)); ax[0].set_yticklabels(names); ax[0].set_xlabel("current on +3V3 rail (mA)")
    ax[0].set_title("Load per block (BUILD_PLAN 2.5)"); ax[0].legend(loc="lower right"); ax[0].grid(axis="x", alpha=0.3)
    for i, r in zip(y, ROWS[::-1]):
        ax[0].text(r[2] + 4, i - 0.2, f"{r[2]:g}", va="center", fontsize=9); ax[0].text(r[1] + 4, i + 0.2, f"{r[1]:g}", va="center", fontsize=9)
    ax[1].bar(["sum typ", "plan typ", "sum peak", "plan peak"], [typ, PLAN_TYP, peak, PLAN_PEAK],
              color=["#2f6fdb", "#9db8ef", "#e07b00", "#f2c48d"])
    ax[1].axhline(LDO_PEAK, color="#d23f31", ls="--"); ax[1].text(0, LDO_PEAK + 15, "Glyph LDO 900 mA peak", color="#d23f31")
    ax[1].set_ylim(0, 1000); ax[1].set_ylabel("mA"); ax[1].set_title("Totals vs LDO limit")
    ax[1].text(0.02, 0.55, f"LiPo 600 mAh:\n{res['lipo_h_at_sum']:.1f} h at {typ:.0f} mA\n{res['lipo_h_at_plan']:.1f} h at 165 mA\n\nLDO heat from 5 V USB:\n{res['ldo_dissipation_typ_W_from_5V']:.2f} W typ, {res['ldo_dissipation_peak_W_from_5V']:.2f} W peak",
               transform=ax[1].transAxes, fontsize=10, va="top")
    for t in ax[1].get_xticklabels():
        t.set_rotation(20)
    fig.suptitle("Power budget (arithmetic from datasheet figures; not measured)", fontsize=13)
    fig.tight_layout(rect=[0, 0, 1, 0.95]); fig.savefig(os.path.join(ROOT, "images", "power_budget.png"), dpi=150); plt.close(fig)
    json.dump(res, open(os.path.join(HERE, "out", "power_budget.json"), "w"), indent=1)
    return res

if __name__ == "__main__":
    print(json.dumps(main(), indent=1))
