## How it works

PPE-1 is a reloadable digital protocol sequencer. A 64-word instruction store, timed waits, counted branches, input sampling and masked pin writes let one execution engine operate several kinds of serial links. The host selects a protocol by uploading a new program. One invocation exchanges up to a byte through each of the transmit and receive shift registers. Programs can also repeat pin operations and sample more bits before publishing the last eight.

## How to test

Supply the system clock and hold active-low reset through several rising edges. With the design enabled, idle host chip-select high and host serial clock low. Drive the host serial interface on ui[0] (chip-select), ui[1] (clock) and ui[2] (data). Send each 24-bit frame most-significant bit first with chip-select low. Its fields are four zero bits, a four-bit command and a 16-bit unsigned argument. Keep data stable before each rising serial edge. Allow at least four system clocks for each serial half-period, chip-select transition and data setup. Raise chip-select to commit the command.

Send CLEAR (1), APPEND (2) once per program word, CONFIG (3) with the low four open-drain mode bits, DATA (4) with the outgoing byte, then START (5) with the number of words. Set ui[3] high to read status on uo[7:0]. Status A0 hexadecimal means idle, A1 running, A2 completed and A4 fault. Set ui[3] low to read the most recent successful result. CLEAR recovers a fault and releases the lanes. ABORT (6) terminates execution and reports a fault. Reset or loss of power requires loading the program again.

For a quick pin test, load hexadecimal words 2111, 1FFF and 0000 with CONFIG equal to zero. START with length 3. Lane 0 drives high during the wait, then releases. Set CONFIG to one and repeat. The same high write now releases lane 0 throughout.

## External hardware

Use a host with compatible digital I/O levels. Connect a common ground. Use external pull-ups on both I²C lines and appropriate idle bias on released peer inputs. The protocol examples use uio[3:0]. UART uses TX and RX on lanes 0 and 1. SPI uses SCLK, MOSI, MISO and active-low select in ascending lane order. I²C uses SCL and SDA on 0 and 1. JTAG uses TCK, TMS, TDI and TDO in ascending order. Pins uio[7:4] are released.

### Streaming and status pages

The third hardware revision adds a two-byte transmit queue and a two-byte receive queue. Each has a single producer and a single consumer. The host sends TXPUSH (8, an unsigned byte) or RXPOP (9, zero argument) while the program keeps running. On ui[4:3], choose page 0 for the last result, 1 for status, 2 for queue status or 3 to peek at the oldest received byte. Keep the selector stable and allow the bus to settle before reading. Queue status bits [5:4] give the transmit count, [3:2] the receive count, [1] room to push and [0] a byte to pop. A full push or empty pop faults and releases the pins. Stop a streaming program with ABORT and use CLEAR to flush the queues before changing protocols.
