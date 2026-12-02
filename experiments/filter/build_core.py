"""Build isolated filter integration from a base engine without changing its RTL."""
import argparse
from pathlib import Path


def one(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f"base RTL structure changed around {old!r}; review integration")
    return text.replace(old,new)


def attach(text):
    text=one(text,"reg [3:0] first, sampled;", "reg [3:0] first, synchronized;")
    text=one(text,"sampled <= first;", "synchronized <= first;")
    text=one(text,"wire _unused =", """wire [3:0] sampled;
    reg [3:0] filter_enable;
    ppe_sample_filter sample_filter (
        .clk(clk), .rst_n(rst_n && !clearing), .sampled(synchronized),
        .enable(filter_enable), .observed(sampled)
    );
    wire _unused =""")
    # Use reset or the CLEAR command synchronously for the filter's history.
    # The expression can reference cmd directly without relying on source order.
    text=text.replace(".rst_n(rst_n && !clearing)",".rst_n(rst_n && !(cmd_valid && cmd == C_CLEAR))")
    text=one(text,"open_drain <= 4'hf;", "open_drain <= 4'hf;\n            filter_enable <= 0;")
    return one(text, "C_CONFIG: open_drain <= arg[3:0];","""C_CONFIG: begin
                            open_drain <= arg[3:0];
                            filter_enable <= arg[7:4];
                        end""")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base",type=Path)
    parser.add_argument("out",type=Path)
    args=parser.parse_args()
    args.out.parent.mkdir(parents=True,exist_ok=True)
    args.out.write_text(attach(args.base.read_text())+"\n"+
                        Path(__file__).with_name('ppe_sample_filter.v').read_text())


if __name__=='__main__': main()
