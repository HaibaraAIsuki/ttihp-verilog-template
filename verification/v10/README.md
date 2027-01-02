# Reproducing V10 checks

The [verification guide](../../docs/V10-verification.md) describes assumptions
and limits. Each line uses a different output directory. Run from the repository
root with the [tool versions](../../evidence/v10/formal/versions.txt) on PATH.
Use Python with assertions enabled. The scripts operate on files and simulators.
They do not access the test equipment.

```sh
export PDK_ROOT=/path/to/ihp-sg13/versions/e73adb4045731ddec21634146d536380057f6a26
export PDK=ihp-sg13cmos5l
bash verification/v10/run.sh /tmp/v10-formal
bash verification/retirement/run.sh /tmp/v10-retirement
python3 -IB verification/quad/run.py /tmp/v10-quad
python3 -IB verification/v10/software/test_images.py
python3 -IB verification/v10/software/compare.py /tmp/v10-loader
python3 -IB verification/v10/spi/run.py /tmp/v10-phases
python3 -IB verification/v10/board/check.py --edges /tmp/v10-formal/edges
python3 -IB verification/v10/monitor/check.py --edges /tmp/v10-formal/edges
python3 -IB verification/v10/gpio/check.py
python3 -IB verification/v10/performance/check.py --simulate
```

Set `V10_SERIAL=1` for the formal suite on smaller hosts. Use the vendor
models for a complete run. If the model directory is missing the summary
explicitly reports the skipped checks. The suite verifies the input hashes
again before it accepts the results. The expected-failure jobs must hit
their assertions. A timeout, a malformed model or a missing trace fails
the test. Preserve the output folder for the logs and counterexamples.

Supply `--reference /path/to/31c4024` to the [software](software),
[board](board) and [performance](performance) checks to repeat the reference
RTL runs too. Both hardware datasets are decoded even without that checkout.
For the [implementation checks](netlist), supply the actual synthesis,
floorplan and post-route files. The formal command above only runs the RTL
suite. The [physical flow](../../docs/V10.md) and the functional gate test
are separate checks.

See the [joint SPI check](../quad/README.md) for the accepted-command
boundary and negative controls. The [implementation audit](../implementation/README.md)
and [post-route propagation screen](../propagation/README.md) need a completed
layout. These scripts and the power and reset models are additional checks.
The [formally checked input set](../../evidence/v10/formal/inputs.sha256)
identifies files consumed or archived by the main RTL suite. Use the
[retirement input set](../../evidence/v10/retirement/inputs.sha256) and
[READ model hashes](../../evidence/v10/quad/summary.json) for those suites.
