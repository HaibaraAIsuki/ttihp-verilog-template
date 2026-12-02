// SPDX-License-Identifier: Apache-2.0
// Replays independently scored transactions on the actual post-route netlist.
// Input open-drain lows combine with the DUT's own live pads on every cycle.
`timescale 1ns/1ps
`default_nettype none
module ppe_pin_replay;
    reg clk=0, rst_n=0, ena=1;
    reg [7:0] ui=1, peer=8'hff;
    wire [7:0] uo, data, oe;
    wire [7:0] pins=(data | ~oe) & peer;
    tt_um_haibara_ppe1 dut (.ui_in(ui),.uo_out(uo),.uio_in(pins),
                             .uio_out(data),.uio_oe(oe),.clk(clk),.rst_n(rst_n),.ena(ena));

    integer fd, lines=0, cycles=0, n, k, fields, raw_diff_cycles=0;
    reg [7:0] raw_diff_lanes=0;
    reg [7:0] rv, ev, uv, pv, want_uo, want_data, want_oe;
    string path;
    initial begin
        if (!$value$plusargs("TRACE=%s",path)) $fatal(1,"supply +TRACE=...");
        fd=$fopen(path,"r");
        if (fd==0) $fatal(1,"trace open failed");
        while (!$feof(fd)) begin
            fields=$fscanf(fd,"%d %h %h %h %h %h %h %h\n",n,rv,ev,uv,pv,want_uo,want_data,want_oe);
            if (fields==8) begin
                if (n<1) $fatal(1,"empty record");
                lines=lines+1;
                for(k=0;k<n;k=k+1) begin
                    rst_n=rv[0]; ena=ev[0]; ui=uv; peer=pv;
                    #10 clk=1; #9;
                    cycles=cycles+1;
                    if ((data & ~want_oe) !== (want_data & ~want_oe)) begin
                        raw_diff_cycles=raw_diff_cycles+1;
                        raw_diff_lanes=raw_diff_lanes | ((data ^ want_data) & ~want_oe);
                        if ($test$plusargs("STRICT_RAW")) $fatal(1,"raw high-Z mismatch line=%0d cycle=%0d expected=%h observed=%h",lines,cycles,{want_uo,want_data,want_oe},{uo,data,oe});
                    end
                    if ({uo,(data & oe),oe} !== {want_uo,(want_data & want_oe),want_oe})
                        $fatal(1,"line=%0d cycle=%0d expected=%h observed=%h",lines,cycles,
                               {want_uo,want_data,want_oe},{uo,data,oe});
                    #1 clk=0;
                end
            end else if (!$feof(fd)) $fatal(1,"bad trace field");
        end
        if (cycles<1000) $fatal(1,"incomplete trace");
        $display("PASS dedicated outputs, GPIO enables and driven values matched for %0d engine cycles (%0d records); high-Z raw-data mismatch cycles=%0d lane_mask=%h",cycles,lines,raw_diff_cycles,raw_diff_lanes);
        $finish;
    end
endmodule
