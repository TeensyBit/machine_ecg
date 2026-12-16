Device (puck) BOM. Test-rig additions and the combined budget are in BOM_RIG.md.

# machine_ecg Budgets (Stream 1)

Numbers also in `docs/budget.json`. Shop total verified by script from `docs/BOM.csv`.

| Budget | Cap Rs | Planned Rs | Headroom Rs | Basis |
|---|---|---|---|---|
| Components (shop, 40 lines) | 5,000 | 4,579 | 421 | `docs/BOM.csv`; every code and price matched in the shop catalog |
| Workshop (3D print) | 2,000 | 1,000 | 1,000 | 85 g x Rs 8/g + Rs 150 setup = Rs 830, plus one-reprint reserve to Rs 1,000. The per-gram rate is the plan's assumption, not confirmed. The catalog states a Rs 3,000 shared workshop cap; the user cap of Rs 2,000 is used. |
| PCB fabrication | 2,000 | 1,200 | 800 | Plan estimate (Rs 600-1,000 for 5 pcs plus shipping/GST). Not a quote; the upload portal pricing is unknown. |
| **Total of the three capped budgets** | 9,000 | **6,779** | 2,221 | |

## Outside parts (listed separately, not in the capped budgets)

| Item | Low Rs | High Rs | Note |
|---|---|---|---|
| Table fan (demo machine) | 1,200 | 2,000 | not in the shop |
| SCT-013-000 split-core CT | 350 | 450 | shop GES026 is only a placeholder |
| CT pigtail (made by a qualified person) | 150 | 150 | a CT must enclose one conductor only |
| CR1220 coin cell (optional) | 30 | 30 | shop lists CR2301 only |
| microSD >= 4 GB, 5 V USB charger and cable | 0 | 0 | team-owned |
| **Outside total** | **1,730** | **2,630** | plan text said about 2,000-2,600 |

Fallback (DC fan + INA219), not counted: INA219 Rs 150, 12 V DC fan Rs 400, GEP019 adapter Rs 299 (shop; would raise the component total to Rs 4,878, still under Rs 5,000).

## Remarks
- If the Rs 199 placeholder GES026 is dropped, the component total falls to Rs 4,380 (headroom Rs 620). The plan keeps it; no change made.
- Unverified: workshop Rs/g rate, PCB price, outside part prices (all plan estimates).
