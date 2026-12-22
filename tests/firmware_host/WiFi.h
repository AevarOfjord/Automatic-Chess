#pragma once
#define WIFI_STA 1
struct HostWiFi {
  void mode(int) {}
  void macAddress(unsigned char *mac) { mac[0] = 0x24; }
};
inline HostWiFi WiFi;
