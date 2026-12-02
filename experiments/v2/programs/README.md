# Conditional-branch examples

Assemble these files with `experiments.v2.firmware.assemble`. They use BRPIN and FAIL from the experimental v2 ISA and also work on compatible later engines. All four protocol families from the baseline remain available.

| File | Behavior and limits |
| --- | --- |
| [I²C write](i2c_write.ppe) and [register read](i2c_read.ppe) | On a receiver NACK, finish the ninth SCL pulse, pull SDA low while SCL is low, release SCL, wait until it reads high, then release SDA. Keep the bus free before setting fault. A bus stuck low still takes the timeout path and cannot be promised a STOP. |
| [UART receiver](uart_rx_rearm.ppe) | Search indefinitely for a start edge. Re-arm after a false start. Reject a bad stop bit. ABORT remains available while searching. |
| [SPI peripheral](spi_target.ppe) | Preload one response byte, release MISO while idle, wait for active-low CS, then exchange one byte. Generate modes 0–3. Supply at least 25 engine ticks per SCK half-period and keep CS active for one half-period around the first and last clock edges. Early CS release takes the fault path. Allow at least 10 engine clocks before selecting another device on shared MISO. If CS stays asserted and SCK stops mid-byte, use ABORT. |
| [I²C write target](i2c_target_write.ppe) | Listen indefinitely for the compiled address and write direction. ACK the address and one incoming byte. Require STOP. Ignore unrelated addresses and read direction while continuing to listen. |
| [I²C read target](i2c_target_read.ppe) | ACK the matching address and read direction, return the staged host byte, require final NACK and STOP. Incoming writes are ignored. |

Each I²C target image uses open-drain mask 3 and drives only SDA. Both lines need pull-ups. Each addressed transfer is one byte. The target checks bounded SCL waits during a matched exchange. The target never stretches SCL itself. While probing a mismatched address, a missing clock can also trigger a bounded wait. The controller starts a fresh transaction after any ignored address. Multi-byte payloads, speculative repeated START after a matching addressed byte, bus arbitration and arbitrary stalls are outside this example.

The conditional-branch generator lives in [firmware.py](../firmware.py). Calling `spi_target_source(3)` returns assembly for SPI mode 3. Calling `i2c_target_source(0x48, read=True)` returns assembly for a one-byte read target at 0x48. The v2 assembler accepts all baseline instructions.
