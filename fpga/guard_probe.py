#!/usr/bin/env python3
"""Connect an independent USB half-TCK pulse to RESET or ENA in a fixture copy."""
import sys,json
from pathlib import Path
from memory_probe import edit
root=Path(sys.argv[1]);out=Path(sys.argv[2])
r=edit(root/'fpga/harness.v',[
('    tt_um_haibara_ppe1 dut(.clk(clk), .rst_n(reset_count == 0), .ena(ena),','''
    reg [1:0] guard_control=0;
    wire guard_write=strobe && opcode==10 && request[27:24]==12;
    wire clear_guard=reset_fixture || guard_write;
    reg peer_pulse_seen=0;
    always @(posedge raw_pulse or posedge clear_guard)
        if(clear_guard)peer_pulse_seen<=0;else peer_pulse_seen<=1;
    always @(posedge clk)
        if(reset_fixture)guard_control<=0;else if(guard_write)guard_control<=request[1:0];
    tt_um_haibara_ppe1 dut(.clk(clk), .rst_n((reset_count==0) && !(raw_pulse && guard_control[0])),
        .ena(ena && !(raw_pulse && guard_control[1])),'''),
('                8: response <= survey_clocks;', '''                8: response <= {28'h4752440,1'b0,guard_control,peer_pulse_seen};''')])
out.write_text(json.dumps(r,indent=2)+'\n')
# Optional 10 ns half-cycle pulse source. Both edges use FPGA clock resources.
# A toggle launched after the rising edge is captured at the falling edge,
# allowing a live pulse to fit entirely between two 50 MHz rising samples.
import os
if os.getenv('PPE_HALF_CYCLE')=='1':
    p=root/'fpga/harness.v'
    extra=edit(p,[
      ('    wire [3:0] raw_value={4{raw_idle ^ raw_pulse}};','''    wire local_fire=strobe && opcode==10 && request[27:24]==13;
    reg pulse_pos=0,pos_end=0,neg_request=0,pulse_neg=0,neg_end=0;
    always @(posedge clk)begin
        if(local_fire && !request[0])pulse_pos<=!pulse_pos;
        if(local_fire && request[0])neg_request<=!neg_request;
        neg_end<=pulse_neg;
    end
    always @(negedge clk)begin pos_end<=pulse_pos;pulse_neg<=neg_request;end
    wire scoped_pulse=raw_pulse | (pulse_pos ^ pos_end) | (pulse_neg ^ neg_end);
    wire [3:0] raw_value={4{raw_idle ^ scoped_pulse}};'''),
      ('@(posedge raw_pulse or posedge clear_guard)','@(posedge scoped_pulse or posedge clear_guard)'),
      ('!(raw_pulse && guard_control[0])','!(scoped_pulse && guard_control[0])'),
      ('!(raw_pulse && guard_control[1])','!(scoped_pulse && guard_control[1])')])
    out.write_text(json.dumps({'usb_probe':r,'local_half_clock':extra},indent=2)+'\n')
