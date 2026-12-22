// Minimal host stand-in for the Arduino core, so tests can run the real arm sketch.
// Everything the sketch does to a pin, servo, or radio is printed as one event line.
#pragma once
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>

#define LOW 0
#define HIGH 1
#define INPUT 1
#define OUTPUT 3
#define INPUT_PULLUP 5

namespace host {
inline uint32_t nowMs = 0;
inline int pins[40] = {};
}  // namespace host

inline uint32_t millis() { return host::nowMs; }
inline void delay(uint32_t ms) { host::nowMs += ms; }
inline void noInterrupts() {}
inline void interrupts() {}
inline void pinMode(int, int) {}
inline int digitalRead(int pin) { return host::pins[pin]; }
inline void digitalWrite(int pin, int value) {
  if (host::pins[pin] != value) printf("%u pin %d %d\n", host::nowMs, pin, value);
  host::pins[pin] = value;
}

struct HostSerial {
  std::string input;  // bytes waiting to be read, as if sent over USB
  void begin(int) {}
  int available() { return static_cast<int>(input.size()); }
  int read() {
    if (input.empty()) return -1;
    char first = input[0];
    input.erase(0, 1);
    return first;
  }
  void println(const char *text = "") { printf("%s\n", text); }
  void write(const uint8_t *data, int length) { fwrite(data, 1, length, stdout); }
  template <typename... Args>
  void printf(const char *format, Args... args) { ::printf(format, args...); }
};
inline HostSerial Serial;
