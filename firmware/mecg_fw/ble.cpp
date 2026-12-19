#include <Arduino.h>
#include <BLEDevice.h>
#include <BLEServer.h>
#include <BLEUtils.h>
#include <BLE2902.h>
#include "config.h"
#include "ble.h"

static BLEServer *server = nullptr;
static BLECharacteristic *imuChar = nullptr;
static BLECharacteristic *micChar = nullptr;
static BLECharacteristic *tempChar = nullptr;
static volatile bool connected = false;
static uint32_t sent = 0;

// The NimBLE host drops a notification (BLE_HS_ENOMEM) when its buffers are full; the library only logs it.
// onStatus tells us, so sendNotify() can wait a moment and retry instead of losing the packet.
static volatile bool notifyFailed = false;
static volatile uint32_t retries = 0, drops = 0;

class StatusCb : public BLECharacteristicCallbacks {
  void onStatus(BLECharacteristic *, Status s, uint32_t) override {
    if (s == ERROR_GATT) notifyFailed = true;
  }
};
static StatusCb statusCb;

static bool sendNotify(BLECharacteristic *c, const uint8_t *d, size_t n) {
  c->setValue(d, n);
  for (int tries = 0; tries < 12; tries++) {
    notifyFailed = false;
    c->notify();
    if (!notifyFailed) return true;
    retries++;
    vTaskDelay(1);                 // 1 ms: lets the controller send a connection event and free buffers
    if (!connected) return false;
  }
  drops++;
  return false;
}

class ServerCb : public BLEServerCallbacks {
  void onConnect(BLEServer *) override { connected = true; }
  // About 53 kB/s of notifications needs a short connection interval, 251 B link-layer packets (a 234 B notification
  // then fits in one) and the 2M PHY. The central (Windows) decides in the end and may refuse some of it.
  void onConnect(BLEServer *srv, ble_gap_conn_desc *desc) override {
    ble_gap_set_data_len(desc->conn_handle, 251, 2120);
    srv->requestConnParams(desc->conn_handle, 6, 12, 0, 400);   // 7.5 to 15 ms, no latency, 4 s timeout
    ble_gap_set_prefered_le_phy(desc->conn_handle, BLE_GAP_LE_PHY_2M_MASK, BLE_GAP_LE_PHY_2M_MASK, 0);
  }
  void onDisconnect(BLEServer *) override {
    connected = false;
    BLEDevice::startAdvertising();
  }
};

void bleBegin() {
  BLEDevice::init(BLE_DEVICE_NAME);
  BLEDevice::setMTU(247);
  server = BLEDevice::createServer();
  server->setCallbacks(new ServerCb());
  BLEService *svc = server->createService(BLE_SERVICE_UUID);
  imuChar = svc->createCharacteristic(BLE_IMU_CHAR_UUID, BLECharacteristic::PROPERTY_NOTIFY);
  imuChar->addDescriptor(new BLE2902());
  imuChar->setCallbacks(&statusCb);
  micChar = svc->createCharacteristic(BLE_MIC_CHAR_UUID, BLECharacteristic::PROPERTY_NOTIFY);
  micChar->addDescriptor(new BLE2902());
  micChar->setCallbacks(&statusCb);
  tempChar = svc->createCharacteristic(BLE_TEMP_CHAR_UUID, BLECharacteristic::PROPERTY_NOTIFY);
  tempChar->addDescriptor(new BLE2902());
  tempChar->setCallbacks(&statusCb);
  svc->start();
  BLEAdvertising *adv = BLEDevice::getAdvertising();
  adv->addServiceUUID(BLE_SERVICE_UUID);
  adv->setScanResponse(true);
  BLEDevice::startAdvertising();
}

bool bleConnected() { return connected; }
uint32_t bleSent() { return sent; }
uint32_t bleRetries() { return retries; }
uint32_t bleDrops() { return drops; }

void bleSendImu(const ImuBlock &b, uint16_t seq) {
  if (!connected) return;
  uint8_t pkt[BLE_HDR_BYTES + IMU_PKT_SAMPLES * 12];
  pkt[0] = PKT_IMU; pkt[1] = b.flags;
  pkt[2] = seq; pkt[3] = seq >> 8;
  pkt[4] = b.t0_us; pkt[5] = b.t0_us >> 8; pkt[6] = b.t0_us >> 16; pkt[7] = b.t0_us >> 24;
  pkt[8] = IMU_PKT_SAMPLES; pkt[9] = 0;
  uint8_t *p = &pkt[BLE_HDR_BYTES];
  for (int i = 0; i < IMU_PKT_SAMPLES; i++)
    for (int k = 0; k < 6; k++) { uint16_t v = (uint16_t)b.s[i][k]; *p++ = v; *p++ = v >> 8; }
  if (sendNotify(imuChar, pkt, sizeof(pkt))) sent++;
}

void bleSendMic(const MicPkt &m, uint16_t seq) {
  if (!connected) return;
  uint8_t pkt[BLE_HDR_BYTES + MIC_PKT_SAMPLES * 2];
  pkt[0] = PKT_MIC; pkt[1] = m.flags;
  pkt[2] = seq; pkt[3] = seq >> 8;
  pkt[4] = m.t0_us; pkt[5] = m.t0_us >> 8; pkt[6] = m.t0_us >> 16; pkt[7] = m.t0_us >> 24;
  pkt[8] = MIC_PKT_SAMPLES; pkt[9] = 0;
  uint8_t *p = &pkt[BLE_HDR_BYTES];
  for (int i = 0; i < MIC_PKT_SAMPLES; i++) { uint16_t v = (uint16_t)m.s[i]; *p++ = v; *p++ = v >> 8; }
  if (sendNotify(micChar, pkt, sizeof(pkt))) sent++;
}

void bleSendTemp(uint32_t t0_us, uint8_t flags, int16_t ds, int16_t die, uint16_t seq) {
  if (!connected) return;
  uint8_t pkt[BLE_HDR_BYTES + 4];
  pkt[0] = PKT_TEMP; pkt[1] = flags;
  pkt[2] = seq; pkt[3] = seq >> 8;
  pkt[4] = t0_us; pkt[5] = t0_us >> 8; pkt[6] = t0_us >> 16; pkt[7] = t0_us >> 24;
  pkt[8] = 2; pkt[9] = 0;
  pkt[10] = (uint16_t)ds; pkt[11] = (uint16_t)ds >> 8;
  pkt[12] = (uint16_t)die; pkt[13] = (uint16_t)die >> 8;
  if (sendNotify(tempChar, pkt, sizeof(pkt))) sent++;
}
