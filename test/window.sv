`timescale 1ns/1ps
`default_nettype none
module window;
reg clk=0,rst_n=0,valid=0;
reg [3:0] cmd;
reg [15:0] arg;
wire [7:0] oe;
wire run,done,fault;
ppe_engine dut(.group_start(1'b0),.inbox(16'b0),.inbox_valid(1'b0),.inbox_fresh(1'b0),.clk(clk),.rst_n(rst_n),.cmd_valid(valid),.cmd(cmd),.arg(arg),
 .pin_in(8'hff),.pin_oe(oe),.running(run),.done(done),.fault(fault));
always #10 clk=~clk;
task automatic send(input [3:0] c,input [15:0] a);
begin
 @(negedge clk); cmd=c;arg=a;valid=1;
 @(posedge clk);#2;
end
endtask
integer phase,i,n;
initial begin
 repeat(2) @(posedge clk);
 #2;rst_n=1;n=0;
 for(phase=0;phase<2;phase=phase+1) begin
   send(1,0);
   for(i=0;i<256;i=i+1) send(2,i[0]==phase[0]?16'h1000:16'h2f0f);
   if(dut.length!==256 || fault!==0) $fatal(1,"upload");
   for(i=phase;i<256;i=i+2) begin
     send(10,{i[7:0],i[7:0]});
     send(5,256);
     if({run,fault,dut.pc,dut.insn}!=={2'b10,1'b0,i[7:0],16'h1000}) $fatal(1,"prime %d",i);
     send(0,0);
     if(run!==1 || dut.pc!==i+1 || dut.insn!==16'h2f0f || oe!==0) $fatal(1,"prefetch %d",i);
     send(0,0);
     if({run,done,fault,oe}!==11'h100) $fatal(1,"containment %d",i);
     send(11,0);
     if({run,done,fault,oe}!==0 || dut.length!==256) $fatal(1,"park %d",i);
     n=n+1;
   end
   // Positive control: this same DRIVE word must pull all four pins low.
   i=1-phase;
   send(10,{i[7:0],i[7:0]});send(5,256);send(0,0);
   if(oe!==8'h0f || dut.pin_out!==0 || fault!==0) $fatal(1,"drive control");
   send(11,0);
 end
 // The second pass left DRIVE at address 2. Replace only words 0 and 1.
 send(1,0);send(2,16'h1000);send(2,16'h1000);send(5,2);send(0,0);send(0,0);
 if(dut.insn!==16'h2f0f || dut.pc!==2 || dut.length!==2) $fatal(1,"stale read");
 send(0,0);
 if({run,done,fault,oe}!==11'h100) $fatal(1,"stale execution");
 send(1,0);send(2,0);send(5,1);send(0,0);
 if({run,done,fault,oe}!==11'h200) $fatal(1,"recovery");
 $display("PASS %0d window ends, 2 DRIVE controls, shorter reload, recovery",n);
 $finish;
end
endmodule
