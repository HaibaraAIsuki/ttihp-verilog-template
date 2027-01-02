# V10 implementation checks

Use three stages from one unmodified Tiny Tapeout LibreLane run. The last
argument must name a new output folder. Run from the repository root with
the pinned IHP PDK installed, the cached Docker image from
[capture.py](capture.py), Yosys, SBY, ABC, Boolector and Icarus.

```sh
P=/path/to/runs/wokwi
export PDK_ROOT=/path/to/ihp-sg13/versions/e73adb4045731ddec21634146d536380057f6a26
bash verification/v10/netlist/run.sh "$P"/06-yosys-synthesis \
    "$P"/13-* "$P"/*-openroad-fillinsertion /tmp/v10-netlist
```

Only use trusted build artifacts. The replay is specific to this TT build.
It validates the synthesis command, paths, driver hash and revision, mounts
the PDK read-only, disables networking, and runs under the caller's UID.
The child checkpoints must leave the emitted Verilog and JSON byte-identical.

## What is checked

* The word-level snapshot is taken after process lowering and flattening.
  A child performs memory expansion and cleanup. The parent continues the
  production flow. Three further checkpoints surround technology mapping.
  The Verilog front end, process lowering and memory expansion remain trusted.
* [cells.py](cells.py) checks binary truth tables and FF semantics for the
  used cells. [mapping.py](mapping.py) builds cut networks with common RAM
  outputs and primary inputs. It checks data, clock and reset inputs, RAM
  control, data and address pins, and the 24 external outputs. Three ABC CEC
  comparisons each have 9,963 outputs. One redundant PC bit is tied low with
  its next value checked. Inverting one OE must produce a counterexample.
* [word.py](word.py) compares the earlier 3,345 state bits with these generic
  primitives. It checks a refinement for known bits. The word side has
  explicit data and X flags. A source X may resolve to either binary value
  on next state. There is a separate no-X check on all 698 external and
  SRAM input bits in the step relation. The 235 discarded word bits have
  free inputs. Aliases, constants, four recoded selectors and the 18 repeated
  register-file address bits have explicit relations. The step miter has
  10,704 predicates. Satisfiable active, restart and idle examples check the
  domain before ABC proves the combined failure output unsatisfiable.
* The first deselected sample permits a different representation. Only
  the two asynchronous release stages are cleared. All 3,086 other gate
  bits are independently arbitrary. A matching source state may choose the
  reset-discarded bus selector and status bits to reproduce the gate CPU's
  incoming read data even with a stale acknowledgement. These choices
  constrain no gate state. The 9,341 checks include quiet external pins,
  disabled RAMs and BIST, the state updates and control functions. An
  inactive RAM's address and write data need not agree on this first sample.
  The uninitialized CPU access width is related on the first live fetch.
* [domains.py](domains.py) checks the recoding domains on the primitive
  network with ABC PDR. The initial sample is deselected. A pulse between
  positive edges may empty the release pipe. Falling-edge state, RAM returns,
  external inputs and the CPU run flag can vary independently in this
  overapproximation. Twelve invariants cover the selector domains, the cold
  CPU state and copies of read indices. Ten covers require each active CPU
  state and width within 32 steps of this model.
* [equiv4.py](equiv4.py) checks the emitted netlists against both DEFs.
  It compares 9,962 stable observations after clock trees, buffering, cell
  resizing and physical-only cell insertion. Functional IHP models provide
  four-state tables. The clock tree must preserve a driven clock. The test
  includes an X-sensitive negative control.

RAM macros share symbolic outputs across the two networks. Their functional
contracts are separate jobs in the [RTL suite](../run.sh). These are digital
checks. The comparison cannot determine clock skew, glitches or the
behavior of an SRAM under a timing violation. Review extracted timing,
physical checks and the functional gate simulation separately.
