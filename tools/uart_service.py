# SPDX-License-Identifier: Apache-2.0
"""Build persistent, half-duplex request/response firmware for PPE-1 V6."""
from .programs import bit_period, delays
from .resident import link


def source(baud=115200):
    period = bit_period(baud)
    return f"""# Persistent UART echo, 8N1, {baud} baud at a 50 MHz system clock.
# Separate RX lane 1 and TX lane 0. One request at a time. Wait for the echo
# before sending again. CHECKPOINT may stop the service at a frame boundary.
DRIVE 1, 1, 0
DRIVE 1, 1, 1
need_idle:
CHECKPOINT
BRPIN 1, 0, need_idle
listen:
CHECKPOINT
BRPIN 1, 1, listen
{delays(period // 2 - 1)}
BRPIN 1, 1, listen
COUNT 8
receive:
{delays(period - 2)}
SAMPLE 1, LSB
LOOP receive
{delays(period - 2)}
BRPIN 1, 0, need_idle
TXFROMRX
COUNT 8
DRIVE 1, 0, 1
{delays(period - 1)}
transmit:
TXBIT 0, LSB
{delays(period - 2)}
LOOP transmit
DRIVE 1, 1, 1
{delays(period - 1)}
JUMP need_idle
"""


def image(baud=115200):
    return link([("service", source(baud))], isa="v6")[0]
