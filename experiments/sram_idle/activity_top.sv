// Simulation instrumentation only. Each engine has its own writable RAM.
// A read is one rising macro-clock edge with MEN=1 and WEN=0.
module ppe_engine(
    input clk,rst_n,cmd_valid,
    input [3:0] cmd,
    input [15:0] arg,
    input [7:0] pin_in,
    output [7:0] pin_out,pin_oe,result,fifo_status,fifo_head,
    output running,done,fault,
    output reg [63:0] old_reads=0,new_reads=0,writes=0,old_edges=0,new_edges=0,
    output reg [63:0] old_read_edges=0,new_read_edges=0
);
    wire [7:0] qout,qoe,qr,qs,qh;
    wire qruns,qdone,qfault;
    baseline_engine baseline(.clk(clk),.rst_n(rst_n),.cmd_valid(cmd_valid),.cmd(cmd),.arg(arg),.pin_in(pin_in),
                             .pin_out(qout),.pin_oe(qoe),.result(qr),.running(qruns),.done(qdone),.fault(qfault),
                             .fifo_status(qs),.fifo_head(qh));
    candidate_engine candidate(.clk(clk),.rst_n(rst_n),.cmd_valid(cmd_valid),.cmd(cmd),.arg(arg),.pin_in(pin_in),
                               .pin_out(pin_out),.pin_oe(pin_oe),.result(result),.running(running),.done(done),.fault(fault),
                               .fifo_status(fifo_status),.fifo_head(fifo_head));
    wire a=baseline.memory_enable, b=candidate.memory_enable;
    wire wa=baseline.append_ok, wb=candidate.append_ok;
    wire ra=a&&!wa, rb=b&&!wb;
    reg old_men=0, new_men=0,old_read=0,new_read=0,history=0;
    always @(posedge clk) begin
        history<=1;
        if(history && {qout,qoe,qr,qruns,qdone,qfault,qs,qh} !==
                      {pin_out,pin_oe,result,running,done,fault,fifo_status,fifo_head})
            $fatal(1,"Architectural state/pin mismatch between paired engines");
        if (history && wa!==wb) $fatal(1,"Write-enable mismatch");
        if (a && wa) writes<=writes+1;
        if (ra) old_reads<=old_reads+1;
        if (rb) new_reads<=new_reads+1;
        if (a!=old_men) old_edges<=old_edges+1;
        if (b!=new_men) new_edges<=new_edges+1;
        if (ra!=old_read)old_read_edges<=old_read_edges+1;
        if (rb!=new_read)new_read_edges<=new_read_edges+1;
        old_men<=a;new_men<=b;old_read<=ra;new_read<=rb;
    end
endmodule
