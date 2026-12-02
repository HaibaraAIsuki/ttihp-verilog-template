#!/usr/bin/env python3
"""Attach the optional serial traffic host to an isolated FPGA fixture copy."""
import sys
from pathlib import Path
from memory_probe import edit
import json
root=Path(sys.argv[1]);out=Path(sys.argv[2])
before='''    serial_master host(.clk(clk), .reset(reset_fixture), .launch(launch || abort_launch),
        .frame(abort_launch ? 24'h060000 : request[23:0]),'''
after='''    wire traffic_launch;
    wire [23:0] traffic_frame;
    wire [31:0] h13,h14,h15;
    traffic_host traffic(.clk(clk),.reset(reset_fixture),.fire(fire),
        .control(strobe && opcode==10 && request[27:24]==9),
        .append(strobe && opcode==10 && request[27:24]==10),
        .select_read(strobe && opcode==10 && request[27:24]==11),
        .arg(request[23:0]),.fifo_status(fifo_status),.head(fifo_head),.status(status),
        .busy(busy),.finished(finished),.manual(launch || abort_launch),.page(status_mux),
        .launch(traffic_launch),.frame(traffic_frame),.h13(h13),.h14(h14),.h15(h15));
    serial_master host(.clk(clk), .reset(reset_fixture), .launch(launch || abort_launch || traffic_launch),
        .frame(abort_launch ? 24'h060000 : traffic_launch ? traffic_frame : request[23:0]),'''
data=edit(root/'fpga/harness.v',[(before,after),('                12: response <= onewire_state;',
    '                12: response <= onewire_state;\n                13: response <= h13;\n                14: response <= h14;\n                15: response <= h15;')])
out.write_text(json.dumps(data,indent=2)+'\n')
