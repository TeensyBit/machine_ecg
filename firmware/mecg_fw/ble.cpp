#include <Arduino.h>
#include <BLEDevice.h>
#include <BLEServer.h>
#include <BLEUtils.h>
#include <BLE2902.h>
#include "config.h"
#include "ble.h"

static BLEServer *server = nullptr;
static BLECharacteristic *imuChar = nullptr;
static volatile bool connected = false;
static uint32_t sent = 0;

class ServerCb : public BLEServerCallbacks {
  void onConnect(BLEServer *) override { connected = true; }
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
  svc->start();
  BLEAdvertising *adv = BLEDevice::getAdvertising();
  adv->addServiceUUID(BLE_SERVICE_UUID);
  adv->setScanResponse(true);
  BLEDevice::startAdvertising();
}

bool bleConnected() { return connected; }
uint32_t bleSent() { return sent; }

void bleSendImu(const ImuBlock &b, uint16_t seq) {
  if (!connected) return;
  uint8_t pkt[BLE_HDR_BYTES + IMU_PKT_SAMPLES * 6];
  pkt[0] = PKT_IMU; pkt[1] = b.flags;
  pkt[2] = seq; pkt[3] = seq >> 8;
  pkt[4] = b.t0_us; pkt[5] = b.t0_us >> 8; pkt[6] = b.t0_us >> 16; pkt[7] = b.t0_us >> 24;
  pkt[8] = IMU_PKT_SAMPLES; pkt[9] = 0;
  uint8_t *p = &pkt[BLE_HDR_BYTES];
  for (int i = 0; i < IMU_PKT_SAMPLES; i++)
    for (int k = 0; k < 3; k++) { uint16_t v = (uint16_t)b.s[i][k]; *p++ = v; *p++ = v >> 8; }
  imuChar->setValue(pkt, sizeof(pkt));
  imuChar->notify();
  sent++;
}
