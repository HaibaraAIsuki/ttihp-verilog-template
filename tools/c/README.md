# Portable microcontroller host

The C99 host loads checked 256-word PPE-1 images and selects a resident program. It is independent of an operating system, allocates no memory, and has no board-specific pin assignments. Supply three functions for the dedicated host input bus, output bus and delay. Never drive the protocol lanes from these functions. Keep the system clock running, deassert reset, select the design and provide exclusive access to the host interface.

```c
#include "ppe1.h"

/* The board port supplies write_ui, read_uo and wait_half.
 * The assembler supplies words, nwords and the inclusive segment endpoints.
 * Here the selected program is an SPI controller using push-pull outputs. */
enum ppe1_rc example(void *board, void (*write_ui)(void *, uint8_t),
                     uint8_t (*read_uo)(void *), void (*wait_half)(void *),
                     const uint16_t *words, unsigned nwords,
                     unsigned first, unsigned last, uint8_t *reply) {
    ppe1_host h;
    enum ppe1_rc rc = ppe1_init(&h, board, write_ui, read_uo, wait_half);
    if (rc != PPE1_OK) return rc;
    if ((rc = ppe1_load(&h, words, nwords)) != PPE1_OK) return rc;
    if ((rc = ppe1_select(&h, first, last, 0, 0)) != PPE1_OK) return rc;
    if ((rc = ppe1_start(&h, 0xa5)) != PPE1_OK) return rc;
    return ppe1_finish(&h, 1000, reply);
}
```

At 50 MHz each callback delay must cover at least 80 ns. Longer delays are valid on the host wires. Host service must still keep up with its application. A software GPIO port on an untested microcontroller makes no throughput guarantee. A board can also use a hardware serial controller if it observes the specified setup, hold, idle levels and chip-select framing. The callbacks write all five host inputs as one value. Separate readback page bits from any externally driven protocol pins.

Use open-drain mask 3 for the I²C programs and 1 for the single-wire program. Changing windows flushes queues and releases all four lanes. Use REQUEST and a reachable CHECKPOINT to stop at a software-defined bus boundary. PARK releases immediately and keeps the image. A timeout in this C driver parks the engine. It may truncate an active frame. The Python compatibility driver issues ABORT on a host timeout. Both report a failure. A CLEAR at the start of a new load discards the old program even if it was still running. Reset and deselection require reloading. A second independent host must never change the window or clear the image behind the driver.

The library tests a checksum of the original host image against the checksum accumulated by RTL while receiving every 16-bit word. The four FIFO outcomes distinguish an empty queue, a full queue, a valid zero byte and a fault. Completed RX bytes may be drained after a later fault. No MCU-specific build or physical RP2350 test has been claimed.

## Test the same C code on the RTL

```sh
mkdir -p runs/c-port
cc -std=c99 -pedantic -Wall -Wextra -Werror -O2 -fPIC -shared \
  tools/c/ppe1.c -o runs/c-port/driver.so
bash verification/build_host.sh runs/c-port/rtl
python3 -B -m verification.c_driver --rtl runs/c-port/rtl/host.so \
  --driver runs/c-port/driver.so --rounds 64 --seed 15303 --json runs/c-port/result.json
```

The test uses the actual wrapper and public pins. An independent receiver decodes every host frame. A fault injector changes both the setup and sample levels for one payload bit, so the frame remains valid and its seal must fail. It also tests different program addresses, the final memory word, stale host state after reset or deselection, FIFO backpressure, a stop request and a noncooperative program. Each host half-period varies pseudorandomly from four to seventeen clocks. These tests exercise digital scheduling, without an analog metastability model.
