#pragma once
#include "Arduino.h"

struct ESP32PWM {
  static void allocateTimer(int) {}
};

class Servo {
 public:
  void setPeriodHertz(int) {}
  int attach(int pin, int, int) {
    pin_ = pin;
    printf("%u attach %d\n", host::nowMs, pin_);
    return 1;
  }
  void detach() {
    printf("%u detach %d\n", host::nowMs, pin_);
    pin_ = -1;
  }
  bool attached() const { return pin_ >= 0; }
  void writeMicroseconds(int us) {
    if (pin_ >= 0) printf("%u servo %d %d\n", host::nowMs, pin_, us);
  }

 private:
  int pin_ = -1;
};
