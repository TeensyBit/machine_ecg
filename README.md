# machine_ecg

An "ECG for machines": a low-cost, retrofit predictive maintenance system for PCB manufacturing equipment and CNC machines.

## Problem

PCB manufacturing equipment and CNC machines break down unexpectedly because of motor degradation, bearing wear, mechanical misalignment, overheating and transmission failures. Many existing machines have no built-in condition monitoring, so manufacturers rely on scheduled maintenance or repair after failure.

## Goal

Build a low-cost retrofit system that monitors:

- Vibration
- Temperature
- Electrical current
- Acoustic signatures

The system should:

1. Establish normal operating behaviour (per-machine baseline)
2. Identify progressive degradation (drift and trend, not just thresholds)
3. Provide early maintenance alerts
4. Require no significant modification to existing machinery (clip-on or non-invasive sensors)

## Fault-to-signal mapping (working assumptions)

| Fault | Primary signals |
|---|---|
| Bearing wear | High-frequency vibration, bearing defect frequencies, acoustic noise |
| Motor degradation | Current signature (harmonics, imbalance), temperature rise |
| Misalignment | Vibration at 1x / 2x running speed |
| Overheating | Temperature trend, rising current |
| Transmission / belt faults | Vibration sidebands, acoustic changes, current ripple |

## Status

Problem definition only. Architecture, hardware and data pipeline to follow.
