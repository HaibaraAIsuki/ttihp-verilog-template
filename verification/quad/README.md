# Four symbolic SPI reads

This checks one READ from cold setup on **all four lanes together**. Use a new
directory for a fresh run. The [result file](../../evidence/v10/quad/summary.json)
includes versions and the SHA-256 fingerprints of the source, fixture and
individual transition systems.

```sh
python3 -IB verification/quad/run.py /tmp/v10-quad --jobs 2
python3 -IB verification/quad/run.py /tmp/v10-quad --review --jobs 2
```

[Build](build.py) extracts the command, routing, port and engine instances
from [owned.v](../../src/owned.v) and brings in the production RTL. It uses
synchronous portable memories. The bench supplies **accepted** aligned MMIO
writes. It sets up sixteen route entries, takes the lease, interleaves four
256-word uploads, seals, sets the window, commits, enables B601 and issues
group ARM and FIRE. Execution begins with deselection. Unwritten SRAM data
is arbitrary. This boundary omits host boot, CPU instruction execution,
request latency and arbitration. It probes response timing for these images,
independently of the number of clocks required to upload them.

The [peer](quad.sv) transmits 0x03, two address bytes and a dummy byte.
The four seven-bit address fields are independent, for 2²⁸
combinations including equal addresses. The upper nine address bits are
zero. UIO feedback on the four response pins is unconstrained each step.
The oracle reads [the 128 bytes](../../programs/v10/rom.hex) directly,
without consulting the engine's table lookup logic.

The master changes pins on rising clock edges. The next rising edge is the
first at which the design can sample a change. The comparator observes data
and OE as they stand before the master's rising edge. It verifies that the
clock counter, command bit index and select agree with a separate sample
calendar. Other checks include route ownership, successful launch, no
unexpected faults, no premature drive in the command interval, all eight
data observations, a return to idle and the held data on the release edge.
In this script the lead is an extra interval before the low phase leading
to the first sample. The four selects assert together.

| Case | Low / high clocks | Additional lead per lane | Sample offsets in clocks | Half-step queried |
| --- | --- | --- | --- | ---: |
| peak | 5 / 4 | 16 each | 0, +1 | 2,842 |
| peak_skew | 5 / 4 | 31, 35, 39, 34 | 0, +1 | 2,888 |
| reserve | 6 / 4 | 16 each | −1, 0, +1 | 2,906 |
| reserve_skew | 6 / 4 | 31, 35, 39, 34 | −1, 0, +1 | 2,952 |
| flipped_bit | 5 / 4 | 16 each | 0, +1 with PPE3 last bit inverted in the oracle | 2,842 |
| early_peak | 5 / 4 | 16 each | −1, 0, +1 | 2,842 |

Each run queries **only** half-step `2*FINISH`. Intermediate failures are
sticky. The sole unconditional assertion also requires the clock count to
equal FINISH and each lane's completion flag to be valid. It would fail at
earlier bounds. Checking only a conditional final assertion at the wrong
step once hid a deliberately flipped bit. Those exploratory runs were
discarded. [The driver](run.py) verifies the single bad-state property,
the absence of BTOR constraints, the 28-bit constant state and the solver
log at the requested bound. A review rebuilds each model byte for byte.
The last two rows must be satisfiable. The driver replays their complete
witnesses through btorsim and repeats the decoded addresses in Icarus with
zero pad feedback. A missing response, an unknown bit on the observed
data, or an undetected control mutation fails the intended check.

These are bounded checks on a digital synchronous fixture. They cannot
establish continuous service, arbitrary input phasing, pad setup/hold
limits, other firmware or tolerance of a missing clock. The [phase sweep,
long board runs and regression programs](../../docs/V10-verification.md)
test complementary cases.
