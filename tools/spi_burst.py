# SPDX-License-Identifier: Apache-2.0
"""Unrolled SPI transfers and a read-only serial NOR identification example."""
from .assembler import assemble


def _half(ticks):
    if not isinstance(ticks,int) or not 2 <= ticks <= 256:
        raise ValueError('half period must be 2..256 engine clocks')
    return ticks


def _wait(n):
    return [f'DELAY {n}'] if n else []


def _bookends(mode, half):
    if mode not in range(4): raise ValueError('SPI mode must be 0..3')
    idle=mode >> 1
    # Preload the data while high impedance, then enable an already-safe idle.
    before=[f'DRIVE 0xb, {8+idle}, 0', f'DRIVE 0xb, {8+idle}, 0xb',
            f'DELAY {max(half,4)}','DRIVE 8, 0, 8',f'DELAY {max(half,4)}']
    after=[f'DELAY {max(half,4)}','DRIVE 8, 8, 8',f'DELAY {max(half,4)}',
           f'DRIVE 9, {8+idle}, 0','END']
    return before, after


def _byte(mode, half, unroll):
    idle=mode>>1
    first=f'DRIVE 1, {1-idle}, 1'; second=f'DRIVE 1, {idle}, 1'
    gap=_wait(half-2)
    # CPHA zero prepares data before the leading edge. CPHA one prepares it
    # one system clock after that edge. The final designated sample is kept.
    if not unroll:
        if half < 3: raise ValueError('two-clock half periods require unrolled code')
        if mode&1:
            return ['COUNT 8','bit:',first,'TXBIT 1, MSB',*gap,second,'SAMPLE 2, MSB',
                    *_wait(half-3),'LOOP bit']
        return ['COUNT 8','bit:','TXBIT 1, MSB',*_wait(half-3),first,'SAMPLE 2, MSB',
                *gap,second,'LOOP bit']
    if mode&1:
        return ([first,'TXBIT 1, MSB',*gap,second,'SAMPLE 2, MSB',*gap])*8
    return (['TXBIT 1, MSB',*gap,first,'SAMPLE 2, MSB',*gap,second])*8


def byte_source(mode=0, half_ticks=5, unroll=None):
    h=_half(half_ticks); init,end=_bookends(mode,h)
    return '\n'.join([f'# SPI mode {mode}, 8-bit full duplex, {h} clocks per half-cycle.',
                      *init,*_byte(mode,h,h==2 if unroll is None else unroll),*end])+'\n'


def jedec_source(half_ticks=5):
    """Mode 0, read identification (0x9F), 24 response bits within one select."""
    h=_half(half_ticks); init,end=_bookends(0,h)
    text=['# Read-only JEDEC ID, serial NOR mode 0. Start with empty RX queue.',
          '# First two response bytes go to RX FIFO. Third byte goes to result.',
          *init,'TXIMM 0x9f','CALL transfer','CALL transfer','RXPUT 1',
          'CALL transfer','RXPUT 1','CALL transfer',*end,'transfer:',
          *_byte(0,h,h==2),'RET']
    return '\n'.join(text)+'\n'


def read_jedec_id(host, polls=128, half_ticks=5):
    """Upload an isolated read-only image, then collect the three returned bytes."""
    host.load(assemble(jedec_source(half_ticks)))
    host.start()
    final=host.finish(polls)
    first,second=host.pop(),host.pop()
    if first is None or second is None or host.pop() is not None:
        raise RuntimeError('incomplete serial NOR identification response')
    # Leave interpretation of manufacturer/type/capacity to the device datasheet.
    return bytes([first,second,final])
