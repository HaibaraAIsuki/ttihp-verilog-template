// SPDX-License-Identifier: Apache-2.0
#include "ppe1.h"

enum { IDLE = 0xa0, RUNNING = 0xa1, DONE = 0xa2, FAULT = 0xa4 };
enum {
    CLEAR = 1, APPEND = 2, CONFIG = 3, DATA = 4, START = 5,
    TXPUSH = 8, RXPOP = 9, WINDOW = 10, PARK = 11, REQUEST = 12, SEAL = 13
};

static void level(ppe1_host *h, uint8_t v) {
    h->write_ui(h->board, v);
    h->wait_half(h->board);
}
static uint8_t page(ppe1_host *h, unsigned p) {
    level(h, (uint8_t)(1u | (p << 3)));
    return h->read_uo(h->board);
}
static void frame(ppe1_host *h, unsigned command, uint16_t arg) {
    uint32_t word = ((uint32_t)command << 16) | arg;
    unsigned n;
    level(h, 9);
    level(h, 8);
    for (n = 24; n > 0; --n) {
        uint8_t v = (uint8_t)(8u | (((word >> (n - 1)) & 1u) << 2));
        level(h, v);
        level(h, (uint8_t)(v | 2u));
    }
    level(h, 8);
    level(h, 9);
    h->wait_half(h->board);
}
static enum ppe1_rc checked(uint8_t s) {
    switch (s) {
        case IDLE: case DONE: return PPE1_OK;
        case RUNNING: return PPE1_BUSY;
        case FAULT: return PPE1_FAULT;
        default: return PPE1_NO_DEVICE;
    }
}
static enum ppe1_rc idle(ppe1_host *h) {
    uint8_t s = page(h, 1);
    return s == DONE ? PPE1_FAULT : checked(s);
}
enum ppe1_rc ppe1_init(ppe1_host *h, void *board, void (*w)(void *, uint8_t),
                        uint8_t (*r)(void *), void (*t)(void *)) {
    if (!h || !w || !r || !t) return PPE1_RANGE;
    h->board = board;
    h->write_ui = w;
    h->read_uo = r;
    h->wait_half = t;
    h->length = 0;
    return checked(page(h, 1));
}
uint16_t ppe1_crc16(const uint16_t *words, size_t length) {
    uint16_t crc = 0xffff;
    size_t i;
    unsigned bit;
    for (i = 0; i < length; ++i) {
        crc ^= words[i];
        for (bit = 0; bit < 16; ++bit) {
            crc = (uint16_t)(((uint32_t)crc << 1) ^ ((crc & 0x8000u) ? 0x1021u : 0u));
        }
    }
    return crc;
}
enum ppe1_rc ppe1_load(ppe1_host *h, const uint16_t *image, size_t length) {
    enum ppe1_rc rc;
    size_t i;
    if (!image || !length || length > 256) return PPE1_RANGE;
    /* Compute the expected seal from caller storage outside the wire transport. */
    uint16_t crc = ppe1_crc16(image, length);
    h->length = 0;
    frame(h, CLEAR, 0);
    if ((rc = idle(h)) != PPE1_OK) return rc;
    for (i = 0; i < length; ++i) frame(h, APPEND, image[i]);
    frame(h, SEAL, crc);
    if ((rc = idle(h)) != PPE1_OK) return rc;
    if (!(page(h, 2) & 0x80u)) return PPE1_FAULT;
    h->length = (uint16_t)length;
    return PPE1_OK;
}
enum ppe1_rc ppe1_select(ppe1_host *h, unsigned first, unsigned last,
                         unsigned open_drain, unsigned input_filter) {
    enum ppe1_rc rc;
    if (first > last || last >= h->length || open_drain > 15 || input_filter > 15)
        return PPE1_RANGE;
    if ((rc = checked(page(h, 1))) != PPE1_OK) return rc;
    frame(h, WINDOW, (uint16_t)(first | (last << 8)));
    frame(h, CONFIG, (uint16_t)(open_drain | (input_filter << 4)));
    return idle(h);
}
enum ppe1_rc ppe1_start(ppe1_host *h, uint8_t payload) {
    enum ppe1_rc rc;
    if (!h->length) return PPE1_RANGE;
    if ((rc = checked(page(h, 1))) != PPE1_OK) return rc;
    /* Power loss/reselection revokes a previously cached image length. */
    if (!(page(h, 2) & 0x80u)) { h->length = 0; return PPE1_FAULT; }
    frame(h, DATA, payload);
    frame(h, START, h->length);
    uint8_t s = page(h, 1);
    return s == RUNNING || s == DONE ? PPE1_OK : (s == IDLE ? PPE1_FAULT : checked(s));
}
enum ppe1_rc ppe1_park(ppe1_host *h) {
    frame(h, PARK, 0);
    return idle(h);
}
enum ppe1_rc ppe1_finish(ppe1_host *h, unsigned polls, uint8_t *result) {
    if (!polls || !result) return PPE1_RANGE;
    while (polls--) {
        uint8_t s = page(h, 1);
        if (s == DONE) { *result = page(h, 0); return PPE1_OK; }
        if (s != RUNNING) return s == IDLE ? PPE1_FAULT : checked(s);
    }
    enum ppe1_rc rc = ppe1_park(h);
    return rc == PPE1_OK ? PPE1_TIMEOUT : rc;
}
enum ppe1_rc ppe1_push(ppe1_host *h, uint8_t value) {
    enum ppe1_rc rc = checked(page(h, 1));
    if (rc != PPE1_OK && rc != PPE1_BUSY) return rc;
    if (!(page(h, 2) & 2u)) return PPE1_FULL;
    frame(h, TXPUSH, value);
    rc = checked(page(h, 1));
    return rc == PPE1_BUSY ? PPE1_OK : rc;
}
enum ppe1_rc ppe1_pop(ppe1_host *h, uint8_t *value) {
    enum ppe1_rc rc;
    if (!value) return PPE1_RANGE;
    rc = checked(page(h, 1));
    if (rc == PPE1_NO_DEVICE) return rc;
    if (!(page(h, 2) & 1u)) return rc == PPE1_FAULT ? rc : PPE1_EMPTY;
    uint8_t data = page(h, 3);
    frame(h, RXPOP, 0);
    *value = data; /* A byte queued before a later fault can still be drained. */
    return PPE1_OK;
}
enum ppe1_rc ppe1_request_stop(ppe1_host *h) {
    enum ppe1_rc rc = checked(page(h, 1));
    if (rc != PPE1_BUSY) return rc;
    frame(h, REQUEST, 0);
    rc = checked(page(h, 1));
    return rc == PPE1_BUSY ? PPE1_OK : rc;
}
