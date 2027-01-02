// SPDX-License-Identifier: Apache-2.0
// Same 256-word image on every PPE, with two selectable entry points.
typedef unsigned u32;
static const unsigned short image[256] = {
    0xd102, 0xe000,  // Guard redirects to word 2 when the test drives lane 0 low.
    0xa580, 0x9105, 0xe000,  // Read table word 128 and branch on its bit 8.
    0x5004, 0x5004, 0,      // Shift out the two most significant bits, then END.
    0x2111, 0,              // Legacy window at 8..9 drives one high tick.
    [128] = 0x0180
};

int demo(unsigned hart) {
    if (hart) return 1;
    volatile u32 *cmd = (volatile u32 *)0x4080;
    volatile u32 *status = (volatile u32 *)0x4040;
    for (unsigned i = 0; i < 4; ++i) {
        cmd[i] = 0x10000;  // CLEAR
        for (unsigned j = 0; j < 256; ++j) cmd[i] = 0x20000 | image[j];
        cmd[i] = 0xda0b3;  // SEAL, CRC over all 256 words, high bytes first
        cmd[i] = 0xa0700;  // WINDOW 0..7
        if ((status[i] & 0x800007) != 0x800000) return 2;
        cmd[i] = 0xeb600;  // Wrong magic must still fault on all four.
        if ((status[i] & 0x800007) != 0x800004) return 5;
        cmd[i] = 0xb0000;  // PARK, preserve sealed image and clear the fault.
        cmd[i] = 0xeb601;
        if ((status[i] & 0x800007) != 0x800000) return 3;
        cmd[i] = 0x30000;  // push-pull
        cmd[i] = 0x50100;  // START with the full upload length
        unsigned budget = 64;
        while ((status[i] & 1) && --budget) {}
        if (!budget || (status[i] & 7) != 2) return 4;
    }
    return 0;
}
