// Minimal host stand-in for the Arduino core, so tests can run the real arm sketch.
// Everything the sketch does to a pin, servo, or radio is printed as one event line.
#pragma once
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>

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
  void begin(int) {}
  void println(const char *) {}
};
inline HostSerial Serial;
