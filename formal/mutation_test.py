"""Check that the cycle oracle detects deliberately altered RTL.

Each copy lives in runs/engine/mutations. The synthesizable source is read only.
Invoke check_engine.py --revision 3 --tests rtl before this script.
"""
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "runs/engine/mutations"
SOURCE = ROOT / "experiments/v3/ppe_engine.v"
# Use unique edits; a change in the DUT must trigger a review of the mutant.
CHANGES = {
    "delay_one_edge_short": ("if (elapsed != imm) begin", "if (elapsed + 1'b1 != imm) begin"),
    "od_high_enabled": ("mask & enable & ~(open_drain[3:0] & value)", "mask & enable"),
    "wrong_tx_bit_order": ("direction ? tx[7] : tx[0]", "direction ? tx[0] : tx[7]"),
    "wrong_rx_lane": ("{rx[6:0], sampled[lane]}", "{rx[6:0], sampled[lane ^ 2'b01]}"),
    "bypass_synchronizer": ("sampled <= first;", "sampled <= pin_in[3:0];"),
    "sampler_timeout_late": ("elapsed == {3'b0, wait_limit}", "elapsed == {3'b0, wait_limit} + 12'd1"),
    "pc_wrap_to_word_zero": ("if (pc >= length)", "if ({1'b0,pc[5:0]} >= length)"),
    "start_accepts_wrong_length": ("arg == {9'd0, length}", "arg[5:0] == length[5:0]"),
    "reverse_conditional_jump": ("else if (sampled[wait_lane] == wait_level)", "else if (sampled[wait_lane] != wait_level)"),
    "drop_simultaneous_tx": ("if (tx_push) begin", "if (tx_push && !tx_get) begin"),
    "rx_pop_lifo": ("(rx_rd ? rx_b : rx_a);", "(rx_count==2 ? (rx_rd ? rx_a : rx_b) : (rx_rd ? rx_b : rx_a));"),
    "erase_fifo_on_restart": ("if (!rst_n || clearing) begin\n            tx_count <= 0;", "if (!rst_n || clearing || (cmd_valid && cmd == C_START)) begin\n            tx_count <= 0;"),
}
VECTORS = ROOT / "runs/engine/check-r3/vectors-1203.hex"


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    source = SOURCE.read_text()
    if not VECTORS.is_file():
        raise SystemExit("Generate the seed-1203 v3 reference trace first.")
    failures = []
    for name, (before, after) in CHANGES.items():
        if source.count(before) != 1:
            raise ValueError(f"{name} no longer identifies exactly one site")
        directory = OUT / name
        directory.mkdir(exist_ok=True)
        mutant = directory / "ppe_engine.v"
        mutant.write_text(source.replace(before, after))
        exe = directory / "sim"
        subprocess.run(["iverilog", "-g2012", "-DPPE_V3", "-s", "engine_trace_tb", "-o", exe,
                        ROOT / "formal/engine_trace_tb.sv", mutant], check=True)
        run = subprocess.run(["vvp", exe, f"+vectors={VECTORS}"], capture_output=True, text=True)
        (directory / "output.log").write_text(run.stdout + run.stderr)
        if run.returncode == 0 or "expected=" not in run.stdout or "got=" not in run.stdout:
            failures.append(name)
        else:
            print(name, "detected", run.stdout.split("edge=", 1)[1].split()[0])
    if failures:
        raise SystemExit(f"Mutants that did not produce an oracle mismatch: {failures}")
    print(f"PASS {len(CHANGES)}/{len(CHANGES)} deliberate faults produced a reference mismatch")


if __name__ == "__main__":
    main()
