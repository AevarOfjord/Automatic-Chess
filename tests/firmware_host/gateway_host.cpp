// Runs the real gateway sketch on a PC: gateway_host <packets to lose> <line from the PC>
#include "../../firmware/esp32_gateway/esp32_gateway.ino"

int main(int, char **argv) {
  host::radioLosses = atoi(argv[1]);
  setup();
  Serial.input = std::string(argv[2]) + "\n";
  while (host::nowMs < 1000) {
    loop();
    delay(1);
  }
}
