"""Run all v4c or v4d induction/cover tasks on the exact nominated RTL files."""
import argparse
import hashlib
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("revision", choices=("4c", "4d"))
    p.add_argument("--rtl", type=Path, required=True)
    p.add_argument("--filter", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    target = a.output.resolve()
    target.mkdir(parents=True, exist_ok=True)
    config = HERE / ("pad_release_engine.sby" if a.revision == "4d" else "sram_c_engine.sby")
    head, files = config.read_text().split("[files]\n")
    records = []
    lines = []
    for path in files.strip().splitlines():
        dest = Path(path).name
        src = {"ppe_engine.v": a.rtl, "ppe_sample_filter.v": a.filter}.get(dest, HERE/path).resolve()
        if any(c.isspace() for c in str(src)):
            p.error("SymbiYosys file paths must not contain whitespace")
        lines.append(f"{dest} {src}")
        records.append(f"{hashlib.sha256(src.read_bytes()).hexdigest()}  {src}\n")
    (target / "inputs.sha256").write_text("".join(records))
    generated = target / "selected.sby"
    generated.write_text(head + "[files]\n" + "\n".join(lines) + "\n")
    subprocess.run(["sby", "-f", "--prefix", str(target/"check"), str(generated)], cwd=target, check=True)


if __name__ == "__main__":
    main()
