"""Emit a resident full-duplex SPI burst with a single active chip-select interval."""
import argparse
from pathlib import Path
from .firmware import assemble


def source(mode, half, nbytes):
    if not 0<=mode<=3 or not 7<=half<=4000 or not 1<=nbytes<=40:
        raise ValueError("expected mode 0..3, half-bit 7..4000 clocks, byte count 1..40")
    idle, polarity = mode >> 1, mode & 1
    lead, trail=1-idle,idle
    calls="CALL transfer\n"*nbytes
    # Blocking queue I/O is confined to byte boundaries with SCLK idle.
    # This slave must permit idle extension while chip select is asserted.
    if polarity==0:
        loop=f"""bits:
TXBIT 1, MSB
DELAY {half-3}
DRIVE 1, {lead}, 1
SAMPLE 2, MSB
DELAY {half-2}
DRIVE 1, {trail}, 1
LOOP bits
"""
    else:
        loop=f"""bits:
DRIVE 1, {lead}, 1
TXBIT 1, MSB
DELAY {half-2}
DRIVE 1, {trail}, 1
SAMPLE 2, MSB
DELAY {half-3}
LOOP bits
"""
    return f"""# SPI mode {mode}, one selected device, {nbytes} byte full-duplex exchange.
DRIVE 0xb, {8+idle}, 0xb
DELAY {half}
DRIVE 8, 0, 8
{calls}DRIVE 8, 8, 8
DELAY {half}
# Release while physical CS and clock data are still at their inactive levels.
DRIVE 0xb, {8+idle}, 0
END
transfer:
TXGET FOREVER
COUNT 8
{loop}RXPUT FOREVER
RET
"""


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode",type=int)
    p.add_argument("half",type=int)
    p.add_argument("nbytes",type=int)
    p.add_argument("output",type=Path)
    a=p.parse_args()
    words=assemble(source(a.mode,a.half,a.nbytes))
    a.output.write_text("".join(f"{x:04x}\n" for x in words))


if __name__=="__main__":
    main()
