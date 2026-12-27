// SPDX-License-Identifier: Apache-2.0
// The firmware reaches the real CPU only through the public boot interface.
// Sample both clock edges. Reject unknown external bits, including releases.
`default_nettype none
module cpu_diff;
    reg clk=0,ena=0,rst_n=0;
    reg [7:0] ui=0, pads=0;
    wire [7:0] uo, data, oe;
    tt_um_haibara_ppe1_cplus dut(.clk(clk), .rst_n(rst_n), .ena(ena),
        .ui_in(ui), .uio_in(pads), .uo_out(uo), .uio_out(data), .uio_oe(oe));
    wire [3:0] accepted;
    wire [31:0] staged;
    for(genvar i=0; i<4; i=i+1) begin: observe
        assign accepted[i]=dut.soc.engine[i].genblk1.p.cmd_valid;
        assign staged[i*8+:8]=dut.soc.engine[i].genblk1.p.staged_tx;
    end
    reg [7:0] image[0:8195];
    integer cycles=0, boot, k;
    reg expect_ack;
    task sample;
        begin
            if(^{uo,data,oe}===1'bx) $fatal(1,"unknown output at %0d",cycles);
            if((!ena || !rst_n) && {uo,data,oe}!==0) $fatal(1,"pins active during reset");
            $display("PIN %b %h",clk,{uo,data,oe});
            if(dut.soc.live) begin
                $display("BUS %h %h %h %h %h %h %h %h %h",
                    {dut.soc.valid,dut.soc.ack,dut.soc.issue,dut.soc.trap,dut.soc.strb},
                    dut.soc.a,dut.soc.d,dut.soc.result,
                    {dut.soc.arm,dut.soc.fire,dut.soc.armed,dut.soc.launches,dut.soc.group_error,
                     dut.soc.rejected,dut.soc.quiet,dut.soc.stream_mode,dut.soc.leased,dut.soc.deny},
                    {accepted,dut.soc.addressed,dut.soc.clear_mail,dut.soc.mail_valid},
                    dut.soc.mail,staged,{dut.soc.done,dut.soc.active,dut.soc.fault});
                if(accepted!==dut.soc.addressed) $fatal(1,"engine and group disagree");
            end
        end
    endtask
    task tick(input [7:0] v);
        begin
            ui=v; #4;
            expect_ack=dut.soc.issue;
            if(boot==2 && dut.soc.issue && dut.soc.io)
                $display("TX %h %h %h %h %h %h %h",dut.soc.a,dut.soc.strb,dut.soc.d,
                    accepted,dut.soc.arm,dut.soc.fire,dut.soc.launches);
            clk=1; #1; cycles=cycles+1; sample();
            if(dut.soc.ack[0]!==expect_ack) $fatal(1,"ack failed at %0d",cycles);
            if(boot==2 && dut.soc.ack[0] && dut.soc.io && dut.soc.strb==0)
                $display("RD %h %h",dut.soc.a,dut.soc.result);
            #4; clk=0; #1; sample();
            if(cycles>60000) $fatal(1,"timeout");
        end
    endtask
    initial begin
        $readmemh("boot.hex",image);
        for(boot=0; boot<3; boot=boot+1) begin
            repeat(4) tick(0);
            ena=1; rst_n=1; repeat(5) tick(0);
            if(uo!==8'h01) $fatal(1,"loader not ready");
            for(k=0;k<8196;k=k+1) tick(image[k]);
            if(uo!==8'h51) $fatal(1,"CRC mismatch");
            tick(8'h40);
            if(boot<2) begin
                // Interrupt the pending PPE2 write or the pending group FIRE
                // after the CPU presents it, before the peripheral takes it.
                while(!(dut.soc.issue && dut.soc.strb==15 &&
                       dut.soc.a==(boot==0 ? 32'h4088 : 32'h402c))) tick(0);
                if(boot==0) rst_n=0; else ena=0;
                #1;
                if({uo,data,oe}!==0) $fatal(1,"asynchronous mask");
            end else begin
                while(!dut.soc.trap[0]) tick(0);
                repeat(4) tick(0);
                if(!dut.soc.finished[0] || !dut.soc.bad || |dut.soc.fault || |oe)
                    $fatal(1,"missing marker, high-address fault, or wrong engine state");
            end
        end
        rst_n=0; repeat(4) tick(0);
        $display("DONE %0d",cycles);
        $finish;
    end
endmodule
`default_nettype wire
