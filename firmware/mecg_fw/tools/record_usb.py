#!/usr/bin/env python3
"""Record the machine_ecg USB stream (firmware built with -DUSB_STREAM=1) to an .npz file. No BLE, no loss.

  python -I record_usb.py --port COM4 --label wheel_on --seconds 60 [--out data]

Frame (little-endian): A5 5A | type u8 | flags u8 | seq u16 | t0_us u32 | n u16 | payload
  type 1 IMU  n=18 samples x 6 int16 (ax ay az gx gy gz), 100 Hz, accel 8192 LSB/g, gyro 65.5 LSB/dps
  type 2 MIC  n=112 int16, 16 kHz
  type 4 TEMP payload ds18b20 int16 (1/16 C), mpu die int16 (raw, C = raw/340 + 36.53)
  type 6 STATUS payload 20 B
Text lines the firmware prints at boot are skipped: the parser only accepts a frame whose type and n are consistent.
Output arrays: imu (N,18,6), imu_t0, imu_seq, imu_flags; mic (M,112), mic_t0, mic_seq, mic_flags; temp (K,2), temp_t0;
plus label, fs_imu, fs_mic. Lost packets are counted from sequence gaps and printed.
"""
import argparse, os, struct, sys, time
import numpy as np
import serial

IMU, MIC, TEMP, STATUS = 1, 2, 4, 6
PAYLOAD = {IMU: lambda n: n * 12, MIC: lambda n: n * 2, TEMP: lambda n: 4, STATUS: lambda n: 20}
NMAX = {IMU: 64, MIC: 512, TEMP: 2, STATUS: 1}


def parse(buf, out, stats):
    """Consume as many complete frames as possible from buf (bytearray); return after trimming it."""
    i = 0
    while True:
        j = buf.find(b"\xa5\x5a", i)
        if j < 0 or len(buf) - j < 12:
            i = max(i, len(buf) - 1) if j < 0 else j
            break
        typ, flags, seq, t0, n = struct.unpack_from("<BBHIH", buf, j + 2)
        if typ not in PAYLOAD or n > NMAX[typ]:
            i = j + 1
            stats["resync"] += 1
            continue
        end = j + 12 + PAYLOAD[typ](n)
        if len(buf) < end:
            i = j
            break
        body = bytes(buf[j + 12:end])
        out[typ].append((seq, flags, t0, body))
        i = end
    del buf[:i]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", default="COM4")
    ap.add_argument("--label", required=True, help="e.g. wheel_off, wheel_on")
    ap.add_argument("--seconds", type=float, default=60)
    ap.add_argument("--out", default="data")
    a = ap.parse_args()

    ser = serial.Serial()
    ser.port = a.port
    ser.baudrate = 115200
    ser.timeout = 0.2
    ser.dtr = False          # do not pulse reset lines when the port opens
    ser.rts = False
    ser.open()

    out = {IMU: [], MIC: [], TEMP: [], STATUS: []}
    stats = {"resync": 0}
    buf = bytearray()
    t_end = time.time() + a.seconds
    last = time.time()
    print(f"recording {a.seconds:.0f} s from {a.port} as '{a.label}' ... (device may take ~2 s after a reset)")
    while time.time() < t_end:
        d = ser.read(8192)
        if d:
            buf += d
            parse(buf, out, stats)
        if time.time() - last >= 1:
            last = time.time()
            print(f"\r imu pkts {len(out[IMU])}  mic pkts {len(out[MIC])}  temp {len(out[TEMP])}  "
                  f"resync {stats['resync']}", end="", flush=True)
    ser.close()
    print()

    def pack(typ, width, dt):
        r = out[typ]
        if not r:
            return (np.zeros((0, width), dt), np.zeros(0, np.uint32), np.zeros(0, np.uint16), np.zeros(0, np.uint8))
        arr = np.stack([np.frombuffer(b, dtype="<i2") for _, _, _, b in r]).astype(dt)
        return arr, np.array([t for _, _, t, _ in r], np.uint32), np.array([s for s, _, _, _ in r], np.uint16), \
            np.array([f for _, f, _, _ in r], np.uint8)

    imu, imu_t0, imu_seq, imu_fl = pack(IMU, 18 * 6, np.int16)
    mic, mic_t0, mic_seq, mic_fl = pack(MIC, 112, np.int16)
    temp, temp_t0, _, _ = pack(TEMP, 2, np.int16)
    imu = imu.reshape(-1, 18, 6)

    def lost(seq):
        if len(seq) < 2:
            return 0
        return int(np.sum((np.diff(seq.astype(np.int64)) % 65536) - 1))

    os.makedirs(a.out, exist_ok=True)
    path = os.path.join(a.out, f"{a.label}_{time.strftime('%Y%m%d_%H%M%S')}.npz")
    np.savez_compressed(path, imu=imu, imu_t0=imu_t0, imu_seq=imu_seq, imu_flags=imu_fl,
                        mic=mic, mic_t0=mic_t0, mic_seq=mic_seq, mic_flags=mic_fl,
                        temp=temp, temp_t0=temp_t0, label=a.label, fs_imu=100, fs_mic=16000)
    print(f"saved {path}")
    print(f"IMU : {len(imu)} pkts = {len(imu) * 18 / a.seconds:.1f} Hz, lost pkts {lost(imu_seq)}")
    print(f"MIC : {len(mic)} pkts = {len(mic) * 112 / a.seconds:.0f} Hz, lost pkts {lost(mic_seq)}")
    print(f"TEMP: {len(temp)} readings, resyncs {stats['resync']}")


if __name__ == "__main__":
    sys.exit(main())
