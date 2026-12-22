#pragma once

/*
 * Shared ESP-NOW identities for the gateway and both arms.
 *
 * 1. Flash the sketches once as they are and open the serial monitor at 115200 baud.
 *    Each board prints its own address at boot, ready to paste below.
 * 2. Optionally copy this file to robot_ids.local.h in the sketch folder
 *    so local MACs stay out of git. robot_ids.local.h wins if present.
 * 3. After editing firmware/robot_ids.h run `make firmware-sync` so both
 *    sketch folders stay identical.
 *
 * Placeholder MACs (0xAA… / 0xFF…) will not route on real hardware.
 */

#if __has_include("robot_ids.local.h")
#include "robot_ids.local.h"
#else

#include <stdint.h>

static uint8_t GATEWAY_MAC[] = {0xAA, 0xAA, 0xAA, 0xAA, 0xAA, 0xAA};
static uint8_t WHITE_ARM_MAC[] = {0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0x01};
static uint8_t BLACK_ARM_MAC[] = {0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0x02};

#ifndef ARM_ID
#define ARM_ID "WHITE"
#endif

#define ROBOT_IDS_PLACEHOLDERS 1

#endif
