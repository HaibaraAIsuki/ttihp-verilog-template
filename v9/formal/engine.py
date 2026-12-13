# SPDX-License-Identifier: Apache-2.0
"""Instrument a disposable copy. Keep the synchronous RAM and actual decode."""
from pathlib import Path
import subprocess
root=Path(__file__).resolve().parents[2]
work=root/'v9/build/engine'
work.mkdir(parents=True,exist_ok=True)
src=(root/'src/ppe_engine.v').read_text()
assert src.count('endmodule')==1
check=r'''
    reg seen=0;
    wire retire=running && !fault && !host_action && rst_n &&
                pc>=base && pc<=last && pc<length;
    wire is_snap=insn==16'ha107 || (insn>=16'ha110 && insn<=16'ha113);
    wire is_fresh=insn>=16'ha114 && insn<=16'ha117;
    always @(posedge clk) begin
        seen<=1;
        if(!seen) assume(!rst_n);
        if(group_start) assume(rst_n && !running && sealed && !fault && !cmd_valid);
        if(seen) begin
            assert(length<=256);
            assert(tx_count<=2 && rx_count<=2);
            assert(!fault || !running);
            assert(!(|pin_oe) || running);
            assert(!( |(pin_oe[3:0]&pin_out[3:0]&open_drain)));
            assert(publish==(retire && insn==16'ha108));
            assert(!publish || publication=={x,y});
            assert(snapshot==(retire && is_snap));
            if(retire && (is_snap || is_fresh))
                assert(inbox_sel==(insn==16'ha107 ? 2'd1 : insn[1:0]));
            assert(!append_ok || (!running && !sealed && memory_addr==length));
            if($past(!rst_n || clearing)) begin
                assert(!running && !fault && !sealed && length==0);
                assert(!pin_oe && !tx_count && !rx_count);
            end
            if($past(group_start)) begin
                assert(running && pc==$past(base) && !equal && !x && !y);
                assert($past(memory_enable && memory_addr==base));
            end
            if($past(retire)) begin
                case($past(insn))
                    16'ha102: assert(x==$past(rx));
                    16'ha103: assert(y==$past(rx));
                    16'ha104: assert(tx==$past(x));
                    16'ha105: assert(tx==$past(y));
                    16'ha106: assert(equal==$past(!(|((rx^y)&x))));
                    16'ha108: assert($past(publish));
                    16'ha109: assert(equal==$past(rx==x));
                endcase
                if($past(is_snap || is_fresh)) begin
                    assert(!fault && pc==$past(next_pc));
                    if($past(is_snap)) begin
                        assert(equal==$past(inbox_valid));
                        assert({x,y}==$past(inbox_valid ? inbox : 16'b0));
                    end else begin
                        assert(equal==$past(inbox_fresh));
                        assert({x,y}==$past({x,y}));
                    end
                end
                if($past(insn[15:5])==11'h280 && $past(imm[3]))begin
                    if($past(lane)==3) assert(fault && !pin_oe);
                    else begin
                        assert(pin_oe[3]==!$past(imm[4] && open_drain[3]));
                        assert(pin_out[3]==$past(imm[4] && !open_drain[3]));
                        assert(pin_oe[$past(lane)]==!$past(tx_bit && open_drain[lane]));
                        assert(pin_out[$past(lane)]==$past(tx_bit && !open_drain[lane]));
                        if($past(direction)) assert(tx==($past(tx)<<1));
                        else assert(tx==($past(tx)>>1));
                    end
                end
                if($past(insn[15:8])==8'ha2)assert(equal==$past(rx==insn[7:0]));
                if($past(insn[15:8])==8'h91)begin
                    if($past(bad_target))assert(fault && !pin_oe);
                    else assert(pc==$past(equal ? {1'b0,target_pc} : next_pc));
                end
            end
            cover(publish && publication==16'h1234);
            cover($past(group_start) && retire && insn==16'ha107 && inbox_valid);
            cover($past(snapshot && insn==16'ha113 && inbox_valid) && {x,y}==16'h5aa5);
            cover($past(snapshot && insn==16'ha110 && !inbox_valid) && !equal);
            cover($past(retire && insn==16'ha116 && inbox_fresh) && equal);
            cover($past(retire && insn[15:8]==8'h91 && equal && !bad_target));
            cover($past(retire && insn==16'h501d) && pin_oe[3]);
            cover(tx_count==2 && rx_count==2);
        end
    end
'''
(work/'instrumented.v').write_text(src)
(work/'forward_properties.vh').write_text(check)
(work/'filter.v').write_text((root/'src/ppe_sample_filter.v').read_text())
(work/'run.sby').write_text('''[tasks]
prove
cover

[options]
prove: mode prove
prove: depth 5
cover: mode cover
cover: depth 15

[engines]
smtbmc boolector

[script]
read -formal -DPPE_PORTABLE_RAM instrumented.v filter.v
prep -top ppe_engine

[files]
forward_properties.vh
instrumented.v
filter.v
''')
subprocess.run(['sby','-f','run.sby'],cwd=work,check=True)
