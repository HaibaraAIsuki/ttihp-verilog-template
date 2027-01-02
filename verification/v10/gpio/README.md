# External host experiment

Run `python3 -IB verification/v10/gpio/check.py` at the repository root.
The [archive](../../../evidence/v10/gpio) contains XZ-compressed CSV
observations, fixture counter pages and image hashes. GPIO snapshots retain
only the 24 wired contacts. Times are relative to the start of a capture.
The board used the [pin constraints](../performance/board.xdc) and a
50 MHz clock. The Pi 4 generated every SPI clock here.

The FPGA ran V10 throughout. The host loaded the original four-enhanced
example (d1 and s1) or the original 2+2 example (c1). The c1 run checks
firmware compatibility on V10. For the original RTL comparison use the
[performance fixture](../performance).

The decoder checks each low and high snapshot, SPI command, ROM response,
invalid address, short frame, recovery, overlap and output-enable counts.
It identifies the active clock from the physical bits in the staggered s1
run. A completed output may settle once to its passive bias while another
lane clocks. Any reassertion or disturbance of a still active lane fails.
The Pi's variable bit periods make this an interoperability test.
