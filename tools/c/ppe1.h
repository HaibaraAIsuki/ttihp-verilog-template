// SPDX-License-Identifier: Apache-2.0
#ifndef PPE1_H
#define PPE1_H

#include <stddef.h>
#include <stdint.h>

/* Portable C99 host for the PPE-1 256-word checked-image interface.
 * The caller supplies exclusive host access. Callbacks never drive uio.
 * Each wait_half must span at least four active system clocks. */
typedef struct {
    void *board;
    void (*write_ui)(void *, uint8_t);
    uint8_t (*read_uo)(void *);
    void (*wait_half)(void *);
    uint16_t length;
} ppe1_host;

enum ppe1_rc {
    PPE1_OK, PPE1_RANGE, PPE1_BUSY, PPE1_FAULT, PPE1_TIMEOUT,
    PPE1_EMPTY, PPE1_FULL, PPE1_NO_DEVICE
};

enum ppe1_rc ppe1_init(ppe1_host *, void *, void (*)(void *,uint8_t),
                        uint8_t (*)(void *), void (*)(void *));
uint16_t ppe1_crc16(const uint16_t *words, size_t length);
enum ppe1_rc ppe1_load(ppe1_host *, const uint16_t *image, size_t length);
enum ppe1_rc ppe1_select(ppe1_host *, unsigned first, unsigned last,
                         unsigned open_drain, unsigned input_filter);
enum ppe1_rc ppe1_start(ppe1_host *, uint8_t payload);
enum ppe1_rc ppe1_finish(ppe1_host *, unsigned polls, uint8_t *result);
enum ppe1_rc ppe1_push(ppe1_host *, uint8_t value);
enum ppe1_rc ppe1_pop(ppe1_host *, uint8_t *value);
enum ppe1_rc ppe1_request_stop(ppe1_host *);
enum ppe1_rc ppe1_park(ppe1_host *);

#endif
