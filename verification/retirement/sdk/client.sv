// SPDX-License-Identifier: Apache-2.0
module client;
    reg clk=0, rst=0;
    reg [7:0] ui=0, bits[0:8195];
    wire [7:0] data,oe,uo;
    tt_um_haibara_ppe1_cplus dut(.clk(clk),.ena(rst),.rst_n(rst),.ui_in(ui),
        .uio_in(8'd0),.uio_out(data),.uio_oe(oe),.uo_out(uo));
    always #5 clk=~clk;
    integer j, clocks=0, pulses=0, denied=0, commands=0;
    always @(posedge clk) begin
        if (dut.soc.issue && dut.soc.strb==15) begin
            if (dut.soc.a==32'h4008) $fatal(1,"client error %0d",dut.soc.d);
            if (dut.soc.a==32'h4080) begin
                if (dut.soc.stream_mode) begin
                    if (dut.soc.d!==0 || denied!=0) $fatal(1,"unexpected stream command");
                    denied<=denied+1;
                end else commands<=commands+1;
            end
        end
        if (oe[0]) begin
            clocks<=clocks+1;
            if (data[0]!==1) $fatal(1,"unexpected low drive");
        end
    end
    always @(posedge oe[0]) if (rst) pulses<=pulses+1;
    initial begin
        $readmemh("client.hex",bits);
        repeat(2) @(negedge clk);
        rst=1;
        repeat(4) @(negedge clk);
        for(j=0;j<8196;j=j+1) begin ui=bits[j]; @(negedge clk); end
        if (uo!==8'h51) $fatal(1,"boot CRC %h",uo);
        ui=8'h40;
        @(negedge clk);
        ui=0;
        for(j=0;j<50000 && !dut.soc.finished[0];j=j+1) @(negedge clk);
        repeat(3) @(negedge clk);
        // Two loads of lengths 3 and 1, four DATA/START pairs, one raw rejection.
        if (uo!==8'hc1 || oe!==0 || clocks!=2050 || pulses!=2 || denied!=1 || commands!=18)
            $fatal(1,"uo=%h clocks=%d pulses=%d denied=%d commands=%d",uo,clocks,pulses,denied,commands);
        $display("PASS SDK length, lease, sticky rejection, stale status, recovery and two pulses");
        $finish;
    end
endmodule
