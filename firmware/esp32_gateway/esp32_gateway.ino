/*
 * Dual-3R ESP-NOW gateway
 *
 * USB newline JSON -> selected arm, and arm status -> USB newline JSON.
 * Radio delivery is not motion completion: only the arm emits DONE/FAULT.
 *
 * Identities: robot_ids.h (copy to robot_ids.local.h with real MACs).
 */
#include <Arduino.h>
#include <ArduinoJson.h>
#include <WiFi.h>
#include <esp_now.h>
#include "robot_ids.h"

#if __has_include(<esp_arduino_version.h>)
#include <esp_arduino_version.h>
#endif

static constexpr size_t MAX_PACKET_BYTES = 240;

// A lost packet is repeated here at once: the arm recognises a command id it already
// has, so a repeat never moves it twice. Only then is the PC told, instead of leaving
// it to wait for its own long timeout.
static constexpr int SEND_ATTEMPTS = 10;
static constexpr uint32_t SEND_RETRY_MS = 20;

static char serialLine[MAX_PACKET_BYTES + 2];
static size_t serialLength = 0;

static uint8_t outgoing[MAX_PACKET_BYTES];
static size_t outgoingLength = 0;
static const uint8_t *outgoingTarget = nullptr;  // set until the arm's radio confirms
static char outgoingId[20] = "";
static char outgoingArm[8] = "";
static int attemptsLeft = 0;
static uint32_t lastSendMs = 0;

enum SendResult { SEND_WAITING, SEND_CONFIRMED, SEND_LOST };
static volatile SendResult sendResult = SEND_WAITING;

static void emitGatewayFault(const char *id, const char *arm, const char *detail) {
  StaticJsonDocument<192> response;
  response["id"] = id;
  response["arm"] = arm;
  response["status"] = "FAULT";
  response["detail"] = detail;
  serializeJson(response, Serial);
  Serial.println();
}

static void forwardArmPacket(const uint8_t *data, int length) {
  if (length <= 0 || length > static_cast<int>(MAX_PACKET_BYTES)) return;
  Serial.write(data, length);
  if (data[length - 1] != '\n') Serial.println();
}

#if defined(ESP_ARDUINO_VERSION_MAJOR) && ESP_ARDUINO_VERSION_MAJOR >= 3
static void onArmData(const esp_now_recv_info_t *, const uint8_t *data, int length) {
  forwardArmPacket(data, length);
}
#else
static void onArmData(const uint8_t *, const uint8_t *data, int length) {
  forwardArmPacket(data, length);
}
#endif

static void transmit() {
  --attemptsLeft;
  lastSendMs = millis();
  sendResult = SEND_WAITING;
  if (esp_now_send(outgoingTarget, outgoing, outgoingLength) != ESP_OK) sendResult = SEND_LOST;
}

static void updateTransmit() {
  if (outgoingTarget == nullptr || sendResult == SEND_WAITING) return;
  if (sendResult == SEND_CONFIRMED) {
    outgoingTarget = nullptr;
  } else if (attemptsLeft == 0) {
    outgoingTarget = nullptr;
    // "timeout" tells the PC that repeating the command is safe.
    emitGatewayFault(outgoingId, outgoingArm, "radio timeout: arm is off or out of range");
  } else if (millis() - lastSendMs >= SEND_RETRY_MS) {
    transmit();
  }
}

static bool addPeer(const uint8_t *address) {
  esp_now_peer_info_t peer = {};
  memcpy(peer.peer_addr, address, 6);
  peer.channel = 0;
  peer.encrypt = false;
  return esp_now_add_peer(&peer) == ESP_OK;
}

static void routeLine() {
  serialLine[serialLength] = '\0';
  StaticJsonDocument<512> command;
  DeserializationError error = deserializeJson(command, serialLine, serialLength);
  if (error) {
    emitGatewayFault("", "WHITE", "malformed JSON");
    return;
  }
  const char *id = command["id"] | "";
  const char *arm = command["arm"] | "";
  if (strlen(id) == 0 || (strcmp(arm, "WHITE") != 0 && strcmp(arm, "BLACK") != 0)) {
    emitGatewayFault(id, arm, "missing id or invalid arm");
    return;
  }
  const uint8_t *target = strcmp(arm, "WHITE") == 0 ? WHITE_ARM_MAC : BLACK_ARM_MAC;
  memcpy(outgoing, serialLine, serialLength);
  outgoingLength = serialLength;
  outgoingTarget = target;
  strncpy(outgoingId, id, sizeof(outgoingId) - 1);
  strncpy(outgoingArm, arm, sizeof(outgoingArm) - 1);
  attemptsLeft = SEND_ATTEMPTS;
  transmit();
}

// Shows this board's own address, ready to paste into robot_ids.h.
static void printMacAddress(const char *board) {
  uint8_t mac[6] = {};
  WiFi.macAddress(mac);
  Serial.printf("%s_MAC {0x%02X, 0x%02X, 0x%02X, 0x%02X, 0x%02X, 0x%02X}\n", board, mac[0],
                mac[1], mac[2], mac[3], mac[4], mac[5]);
}

void setup() {
  Serial.begin(115200);
#if defined(ROBOT_IDS_PLACEHOLDERS) && ROBOT_IDS_PLACEHOLDERS
  Serial.println("{\"status\":\"FAULT\",\"detail\":\"placeholder MACs — edit robot_ids.h\"}");
#endif
  printMacAddress("GATEWAY");
  WiFi.mode(WIFI_STA);
  if (esp_now_init() != ESP_OK) {
    emitGatewayFault("", "WHITE", "ESP-NOW initialization failed");
    return;
  }
  esp_now_register_recv_cb(onArmData);
  // Core 3.3 changed the first argument's type; `auto` accepts both. (The Arduino
  // builder cannot handle a template function here.)
  esp_now_register_send_cb([](auto *, esp_now_send_status_t status) {
    sendResult = status == ESP_NOW_SEND_SUCCESS ? SEND_CONFIRMED : SEND_LOST;
  });
  if (!addPeer(WHITE_ARM_MAC) || !addPeer(BLACK_ARM_MAC)) {
    emitGatewayFault("", "WHITE", "peer registration failed");
  }
}

void loop() {
  updateTransmit();
  while (Serial.available()) {
    char value = static_cast<char>(Serial.read());
    if (value == '\n') {
      if (serialLength > 0) routeLine();
      serialLength = 0;
    } else if (serialLength < MAX_PACKET_BYTES) {
      serialLine[serialLength++] = value;
    } else {
      serialLength = 0;
      emitGatewayFault("", "WHITE", "USB packet exceeds 240 bytes");
    }
  }
}
