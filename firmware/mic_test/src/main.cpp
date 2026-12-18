// machine_ecg - ICS-43434 I2S mic test (Glyph ESP32-S3)
// Wiring (CONTEXT.md): SCK = IO15, WS = IO16, SD = IO17, LR -> GND (left channel), 3V3, GND.
// Prints RMS / peak level once per 250 ms. Tap or blow on the mic and the numbers should jump.
#include <Arduino.h>
#include <driver/i2s.h>
#include <math.h>

static const i2s_port_t PORT = I2S_NUM_0;
static const int PIN_SCK = 15, PIN_WS = 16, PIN_SD = 17;
static const int FS = 16000;        // 16 kHz is valid for the ICS-43434 (18.75-23 kHz is not)
static const int N = 512;           // samples per read (32 ms)

static int32_t buf[N];

void setup() {
  Serial.begin(115200);
  delay(1500);

  i2s_config_t cfg = {};
  cfg.mode = (i2s_mode_t)(I2S_MODE_MASTER | I2S_MODE_RX);
  cfg.sample_rate = FS;
  cfg.bits_per_sample = I2S_BITS_PER_SAMPLE_32BIT;   // mic sends 24 bit in a 32 bit slot
  cfg.channel_format = I2S_CHANNEL_FMT_ONLY_LEFT;    // LR pin tied to GND = left
  cfg.communication_format = I2S_COMM_FORMAT_STAND_I2S;
  cfg.intr_alloc_flags = ESP_INTR_FLAG_LEVEL1;
  cfg.dma_buf_count = 6;
  cfg.dma_buf_len = N;
  cfg.use_apll = false;

  i2s_pin_config_t pins = {};
  pins.mck_io_num = I2S_PIN_NO_CHANGE;
  pins.bck_io_num = PIN_SCK;
  pins.ws_io_num = PIN_WS;
  pins.data_out_num = I2S_PIN_NO_CHANGE;
  pins.data_in_num = PIN_SD;

  if (i2s_driver_install(PORT, &cfg, 0, NULL) != ESP_OK ||
      i2s_set_pin(PORT, &pins) != ESP_OK) {
    Serial.println("I2S init FAILED");
    while (true) delay(1000);
  }
  Serial.println("ICS-43434 test running, 16 kHz");
}

void loop() {
  size_t got = 0;
  i2s_read(PORT, buf, sizeof(buf), &got, portMAX_DELAY);
  int n = got / sizeof(int32_t);
  if (n == 0) return;

  double sum = 0, mean = 0;
  int32_t peak = 0;
  for (int i = 0; i < n; i++) mean += (buf[i] >> 8);   // 24-bit signed
  mean /= n;                                            // remove DC offset
  for (int i = 0; i < n; i++) {
    double s = (buf[i] >> 8) - mean;
    sum += s * s;
    int32_t a = abs((int32_t)s);
    if (a > peak) peak = a;
  }
  double rms = sqrt(sum / n);
  double dbfs = 20.0 * log10((rms + 1.0) / 8388608.0);  // full scale = 2^23

  static uint32_t last = 0;
  if (millis() - last >= 250) {
    last = millis();
    Serial.printf("rms=%8.0f  peak=%8ld  %6.1f dBFS\n", rms, (long)peak, dbfs);
  }
}
