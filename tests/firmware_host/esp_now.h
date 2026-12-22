#pragma once
#include "Arduino.h"

typedef int esp_err_t;
#define ESP_OK 0
struct esp_now_peer_info_t {
  uint8_t peer_addr[6];
  int channel;
  bool encrypt;
};
typedef void (*esp_now_recv_cb_t)(const uint8_t *, const uint8_t *, int);
namespace host {
inline esp_now_recv_cb_t receive = nullptr;
}
inline int esp_now_init() { return ESP_OK; }
inline int esp_now_add_peer(const esp_now_peer_info_t *) { return ESP_OK; }
inline int esp_now_register_recv_cb(esp_now_recv_cb_t callback) {
  host::receive = callback;
  return ESP_OK;
}
typedef enum { ESP_NOW_SEND_SUCCESS = 0, ESP_NOW_SEND_FAIL } esp_now_send_status_t;
typedef void (*esp_now_send_cb_t)(const uint8_t *, esp_now_send_status_t);
namespace host {
inline esp_now_send_cb_t sent = nullptr;
inline int radioLosses = 0;  // how many packets to lose before one arrives
}  // namespace host
inline int esp_now_register_send_cb(esp_now_send_cb_t callback) {
  host::sent = callback;
  return ESP_OK;
}
inline int esp_now_send(const uint8_t *, const uint8_t *data, size_t length) {
  printf("%u status %.*s\n", host::nowMs, static_cast<int>(length), data);
  if (host::sent != nullptr) {
    bool lost = host::radioLosses > 0;
    if (lost) --host::radioLosses;
    host::sent(nullptr, lost ? ESP_NOW_SEND_FAIL : ESP_NOW_SEND_SUCCESS);
  }
  return ESP_OK;
}
