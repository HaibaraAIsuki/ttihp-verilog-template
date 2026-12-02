"""Alternately sampled JTAG DR scanner. Use the filter profile actually configured."""
from .assembler import assemble
from .programs import jtag_source


def margin_scan_source(nbits=8, ir=2, ir_bits=4, filtered=False):
    """Move the observed raw TDO sample close to TCK rising without a post-edge assumption."""
    original=jtag_source(nbits,ir,ir_bits)
    pattern='SAMPLE 3, LSB\nCALL clock'
    if pattern not in original: raise ValueError('missing DR shift operation')
    # Keep the raw observation before TCK rises for both profiles. The filter
    # needs four equal samples, so its pre-edge setup requirement is four ticks.
    lead=1
    return original.replace(pattern,'CALL read_clock') + f"""
# DR sample is timed separately from the TCK routines for TAP state transitions.
# Use {'TDO filter enabled (CONFIG 0x80)' if filtered else 'TDO filter bypassed (CONFIG 0)'}.
read_clock:
DRIVE 1, 1, 1
DELAY {lead}
SAMPLE 3, LSB
DELAY {23-lead}
DRIVE 1, 0, 1
DELAY 22
RET
"""


def margin_scan_image(nbits=8,ir=2,ir_bits=4,filtered=False):
    return assemble(margin_scan_source(nbits,ir,ir_bits,filtered))
