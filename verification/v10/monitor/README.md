# Public-port comparator

Run `python3 -IB verification/v10/monitor/check.py` from the project root
to decode [the six observed GPIO wires](../../../evidence/v10/monitor).
Add `--edges /tmp/v10-formal/edges` to regenerate the test and compare all
traces with their recorded hashes. The fixture samples all 24 DUT output
bits, including OE and released UIO data, every test cycle. The 18 other
contacts are reserved as inputs. The only external outputs are a gated
four-bit readout, a marker and a strobe.

Twelve boots produce 176,792 stimulus cycles encoded in 3,542 commands and
98,352 nibbles. The test checks cycle alignment, drive pulses, releases,
status, malformed transactions, recovery and SPI reads at 6/4 and 5/4
core ticks. The cycle reference comes from RTL. The generator applies
separate semantic checks at selected points. A simulation with one stored
reference bit inverted must set the failure flag. The Pi read 64 copies
of one completed physical comparison. Those copies repeat the scan of the
same result. See [the directed tests](../board) for internal bus observations.
