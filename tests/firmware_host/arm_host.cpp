// Runs the real arm sketch on a PC. Reads one instruction per line from stdin:
//   pin <gpio> <level>   set an input level
//   boot                 call setup()
//   run <ms>             run loop() until that much simulated time has passed
//   send <json>          deliver a radio packet
//   sync                 print "sync", so a live caller knows it has read everything
#include "../../firmware/esp32_arm_receiver/esp32_arm_receiver.ino"

int main() {
  char line[512];
  while (fgets(line, sizeof(line), stdin)) {
    line[strcspn(line, "\r\n")] = '\0';
    int a = 0, b = 0;
    if (sscanf(line, "pin %d %d", &a, &b) == 2) {
      host::pins[a] = b;
    } else if (strcmp(line, "boot") == 0) {
      setup();
    } else if (sscanf(line, "run %d", &a) == 1) {
      for (uint32_t end = host::nowMs + a; host::nowMs < end;) loop();
    } else if (strcmp(line, "sync") == 0) {
      puts("sync");
      fflush(stdout);
    } else if (strncmp(line, "send ", 5) == 0) {
      host::receive(nullptr, reinterpret_cast<uint8_t *>(line + 5), strlen(line + 5));
    }
  }
}
