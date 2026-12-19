// machine_ecg firmware: MPU-6050 (1 kHz), ICS-43434 mic (16 kHz) and DS18B20 (1 Hz),
// streamed over BLE only. Spec: docs/firmware/FIRMWARE_REQUIREMENTS.md. Dashboard: tools/dashboard.html.
//
// The USB serial port is silent by default (nothing is printed and no commands are read).
// For bench debugging, set UART_DEBUG=1 (config.h) to get the old text/binary output back:
//   S start   X stop   T text (CSV) mode   B binary mode   P print status   ? help
// Binary frame: A5 5A | type u8 | flags u8 | seq u16 | t0_us u32 | n u16 | payload  (little-endian).
#include <Arduino.h>
#include "config.h"
#include "imu.h"
#include "ble.h"
#include "mic.h"
#include "temp.h"

static uint16_t seqImu = 0, seqMic = 0, seqTemp = 0;

#if UART_DEBUG
static bool binaryMode = USB_STREAM;
static bool streaming = true;
static uint16_t seqStat = 0;
static uint32_t uartDrops = 0;
static bool uartGap = false;
static uint32_t lastStat = 0;
static double micSumSq = 0; static uint32_t micN = 0; static int micPeak = 0;

static void put16(uint8_t *p, uint16_t v) { p[0] = v; p[1] = v >> 8; }
static void put32(uint8_t *p, uint32_t v) { p[0] = v; p[1] = v >> 8; p[2] = v >> 16; p[3] = v >> 24; }

// Returns false (and counts a drop) if the host is not reading fast enough. Never blocks the sensor path.
static bool uartWrite(const uint8_t *buf, size_t n) {
  if ((size_t)Serial.availableForWrite() < n) { uartDrops++; uartGap = true; return false; }
  Serial.write(buf, n);
  return true;
}

static void sendImuBinary(const ImuBlock &b, uint16_t seq) {
  uint8_t pkt[2 + 10 + IMU_PKT_SAMPLES * IMU_SAMPLE_BYTES];
  pkt[0] = 0xA5; pkt[1] = 0x5A;
  pkt[2] = PKT_IMU;
  pkt[3] = b.flags | (uartGap ? FLAG_GAP : 0);
  put16(&pkt[4], seq);
  put32(&pkt[6], b.t0_us);
  put16(&pkt[10], IMU_PKT_SAMPLES);
  uint8_t *p = &pkt[12];
  for (int i = 0; i < IMU_PKT_SAMPLES; i++)
    for (int k = 0; k < 6; k++) { put16(p, (uint16_t)b.s[i][k]); p += 2; }
  if (uartWrite(pkt, sizeof(pkt))) uartGap = false;
}

static void sendMicBinary(const MicPkt &m, uint16_t seq) {
  uint8_t pkt[2 + 10 + MIC_PKT_SAMPLES * 2];
  pkt[0] = 0xA5; pkt[1] = 0x5A;
  pkt[2] = PKT_MIC; pkt[3] = m.flags | (uartGap ? FLAG_GAP : 0);
  put16(&pkt[4], seq);
  put32(&pkt[6], m.t0_us);
  put16(&pkt[10], MIC_PKT_SAMPLES);
  uint8_t *p = &pkt[12];
  for (int i = 0; i < MIC_PKT_SAMPLES; i++) { put16(p, (uint16_t)m.s[i]); p += 2; }
  if (uartWrite(pkt, sizeof(pkt))) uartGap = false;
}

static void sendImuText(const ImuBlock &b) {
  // t_us is the block start; per-sample time = t_us + i * 1000000 / IMU_RATE_HZ
  static char line[IMU_PKT_SAMPLES * 56 + 8];
  size_t len = 0;
  for (int i = 0; i < IMU_PKT_SAMPLES; i++) {
    len += snprintf(line + len, sizeof(line) - len, "%lu,%d,%d,%d,%d,%d,%d\n",
                    (unsigned long)(b.t0_us + (uint32_t)i * (1000000UL / IMU_RATE_HZ)),
                    b.s[i][0], b.s[i][1], b.s[i][2], b.s[i][3], b.s[i][4], b.s[i][5]);
  }
  if (uartWrite((const uint8_t *)line, len)) uartGap = false;
}

static void sendStatus() {
  ImuStats s = imuStats();
  if (binaryMode) {
    // STATUS payload: samples u32 | overflows u32 | uart_drops u32 | sync_errors u32 | rate_x10 u16 | who_am_i u8 | pad u8
    uint8_t pkt[2 + 10 + 20];
    pkt[0] = 0xA5; pkt[1] = 0x5A;
    pkt[2] = PKT_STATUS; pkt[3] = 0;
    put16(&pkt[4], seqStat++);
    put32(&pkt[6], (uint32_t)esp_timer_get_time());
    put16(&pkt[10], 1);
    put32(&pkt[12], s.samples);
    put32(&pkt[16], s.overflows);
    put32(&pkt[20], uartDrops);
    put32(&pkt[24], s.sync_errors);
    put16(&pkt[28], (uint16_t)(s.rate_hz * 10.0f));
    pkt[30] = s.who_am_i; pkt[31] = 0;
    uartWrite(pkt, sizeof(pkt));
  } else {
    char l[240];
    int n = snprintf(l, sizeof(l), "# STAT samples=%lu rate=%.1fHz overflow=%lu uart_drop=%lu sync_err=%lu who=0x%02X mic_pkts=%lu mic_drop=%lu mic_rms=%.0f mic_peak=%d\n",
                     (unsigned long)s.samples, s.rate_hz, (unsigned long)s.overflows,
                     (unsigned long)uartDrops, (unsigned long)s.sync_errors, s.who_am_i,
                     (unsigned long)micPackets(), (unsigned long)micDrops(), micN ? sqrt(micSumSq / micN) : 0.0, micPeak);
    micSumSq = 0; micN = 0; micPeak = 0;
    uartWrite((const uint8_t *)l, n);
  }
}

static void printHeader() {
  Serial.printf("# machine_ecg firmware. MPU-6050 %d Hz, accel +-%d g (%d LSB/g), gyro %.1f LSB/dps, SDA=%d SCL=%d\n",
                IMU_RATE_HZ, 2 << IMU_ACCEL_FS_SEL, 16384 >> IMU_ACCEL_FS_SEL, 131.0f / (1 << IMU_GYRO_FS_SEL),
                PIN_I2C_SDA, PIN_I2C_SCL);
  Serial.println("# columns: t_us,ax,ay,az,gx,gy,gz (raw counts). Commands: S start, X stop, T text, B binary, P status");
}

static void handleCommand(char c) {
  switch (c) {
    case 'S': case 's': if (!streaming) { imuStart(); streaming = true; } break;
    case 'X': case 'x': if (streaming) { imuStop(); streaming = false; } break;
    case 'T': case 't': binaryMode = false; break;
    case 'B': case 'b': binaryMode = true; break;
    case 'P': case 'p': sendStatus(); break;
    case '?': printHeader(); break;
    default: break;
  }
}

static void sendTempUart(const TempReading &r, int16_t die) {
  if (binaryMode) {
    uint8_t pkt[2 + 10 + 4];
    pkt[0] = 0xA5; pkt[1] = 0x5A; pkt[2] = PKT_TEMP; pkt[3] = r.flags | (uartGap ? FLAG_GAP : 0);
    put16(&pkt[4], seqTemp); put32(&pkt[6], r.t_us); put16(&pkt[10], 2);
    put16(&pkt[12], (uint16_t)r.raw); put16(&pkt[14], (uint16_t)die);
    uartWrite(pkt, sizeof(pkt));
  } else {
    char l[96];
    float dieC = die == TEMP_INVALID ? 0.0f : die / 340.0f + 36.53f;
    int n;
    if (r.raw == TEMP_INVALID) n = snprintf(l, sizeof(l), "# TEMP probe=INVALID (no probe or CRC error, errors=%lu) mpu_die=%.1fC\n", (unsigned long)tempErrors(), dieC);
    else n = snprintf(l, sizeof(l), "# TEMP probe=%.2fC mpu_die=%.1fC\n", r.raw / 16.0f, dieC);
    uartWrite((const uint8_t *)l, n);
  }
}
#endif  // UART_DEBUG

// Drains the mic queue to BLE.
// Sends at most maxPkts packets and returns how many it sent. It must never run until the queue is empty: the mic
// task produces 143 packets/s, so a BLE link slower than that would keep the loop here and starve the IMU.
static int pumpMic(int maxPkts) {
  MicPkt m;
  int n = 0;
  while (n < maxPkts && micGet(m)) {
    n++;
    bleSendMic(m, seqMic);
#if UART_DEBUG
    if (streaming) {
      for (int i = 0; i < MIC_PKT_SAMPLES; i++) { micSumSq += (double)m.s[i] * m.s[i]; if (abs(m.s[i]) > micPeak) micPeak = abs(m.s[i]); }
      micN += MIC_PKT_SAMPLES;
      if (binaryMode) sendMicBinary(m, seqMic);
    }
#endif
    seqMic++;
  }
  return n;
}

// Once per second: DS18B20 (1/16 C) plus MPU-6050 die temperature.
static void pumpTemp() {
  TempReading r;
  if (!tempGet(r)) return;
  int16_t die = TEMP_INVALID;
  if (!imuDieTemp(die)) die = TEMP_INVALID;
  bleSendTemp(r.t_us, r.flags, r.raw, die, seqTemp);
#if UART_DEBUG
  sendTempUart(r, die);
#endif
  seqTemp++;
}

void setup() {
#if UART_DEBUG
  Serial.setTxBufferSize(16384);   // must come before begin(); gives the host time to catch up
  Serial.begin(115200);            // USB CDC ignores the baud rate
  uint32_t t = millis();
  while (!Serial && millis() - t < 3000) delay(10);
  delay(USB_STREAM ? 4000 : 200);   // recording build: gives the PC time to open the port before the boot messages
  if (!USB_STREAM) printHeader();
#endif
  // A missing IMU is retried every 2 s (nothing is printed unless UART_DEBUG).
  while (!imuBegin()) {
#if UART_DEBUG
    Serial.println("# ERROR: MPU-6050 not found on I2C (check SDA/SCL, 3V3, GND, address 0x68). Retrying every 2 s.");
#endif
    delay(2000);
  }
  bool micOk = micBegin(), tempOk = tempBegin();
#if UART_DEBUG
  ImuStats s = imuStats();
  Serial.printf("# MPU-6050 found, WHO_AM_I=0x%02X (0x68 expected on a genuine part)\n", s.who_am_i);
  Serial.println(micOk ? "# mic: ICS-43434 16 kHz left slot, SCK=16 WS=18 SD=17" : "# ERROR: I2S mic init failed");
  Serial.println(tempOk ? "# temp: DS18B20 on 1-Wire, GPIO9, 1 Hz" : "# ERROR: temperature task failed to start");
#else
  (void)micOk; (void)tempOk;
#endif
  bleBegin();
#if UART_DEBUG
  Serial.println("# BLE advertising as " BLE_DEVICE_NAME);
  lastStat = millis();
#endif
  imuStart();
}

void loop() {
#if UART_DEBUG
  while (Serial.available()) handleCommand((char)Serial.read());
  if (!streaming) { pumpMic(8); delay(5); return; }
#endif
  // IMU first and non-blocking (timeout 0), then a bounded slice of mic packets, so neither stream can starve the other.
  ImuBlock b;
  bool gotImu = imuReadBlock(b, 0);
  if (gotImu) {
    bleSendImu(b, seqImu);
#if UART_DEBUG
    if (binaryMode) sendImuBinary(b, seqImu); else sendImuText(b);
#endif
    seqImu++;
  }
  int sentMic = pumpMic(4);
  pumpTemp();
  if (!gotImu && sentMic == 0) vTaskDelay(1);   // nothing to do right now: yield 1 tick
#if UART_DEBUG
  if (millis() - lastStat >= 1000) {
    lastStat = millis();
    sendStatus();
  }
#endif
}
