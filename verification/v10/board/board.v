// SPDX-License-Identifier: Apache-2.0
// FPGA-only digital observer. 50 MHz. No upload bypass, clock gating or CPU patch.
// UI is a slow host port. Its commands never replace a sample in a running test.
`default_nettype none
module board(input wire clk,input wire [7:0] ui,output wire [7:0] uo,inout wire [7:0] uio);
    localparam LOCK=0, LINK=1, SETTLE=2, LOAD=3, CHECK=4, LAUNCH=5,
               RUN=6, DRAIN=7, REPORT=8, CONFIG=9;
    reg [3:0] state=LOCK;
    reg [4:0] id=0;
    reg [1:0] key=0, page=0;
    reg [7:0] answer=0;
    reg [29:0] watchdog=0;
    (* ASYNC_REG="TRUE" *) reg [7:0] h1=0,h2=0;
    reg old=0;
    wire strobe=h2[7] && !old && h2[3];
    wire [5:0] sym={h2[6:4],h2[2:0]};
    reg [16:0] n=0;
    wire busy=state>=SETTLE && state<=DRAIN;
    wire run=state==RUN;
    wire init=state==SETTLE;
    reg [3:0] rom[0:262143];
    reg [15:0] crc[0:31];
    initial begin
        $readmemh("boot.hex",rom);
        $readmemh("crc.hex",crc);
    end
    reg [3:0] nibble;
    reg [15:0] trailer;
    wire [12:0] next_digit=state==LOAD ? n[12:0]+1'b1 : 13'b0;
    always @(posedge clk) begin
        nibble<=rom[{id,next_digit}];
        if(init) trailer<=crc[id];
        else if(state==LOAD && n>=8192) trailer<={trailer[11:0],4'b0};
    end
    (* KEEP="TRUE", DONT_TOUCH="TRUE" *) reg live=0;
    wire [7:0] status,dout,oe;
    wire [7:0] input_byte=state==LOAD ? (n<8192 ? {4'h8,nibble} : {4'h9,trailer[15:12]}) :
                          state==LAUNCH ? 8'h40 : 8'h00;
    reg [7:0] width, last_oe, drives, pulses;
    reg [1:0] phase;
    wire inject=(phase==1 && width==0) || (phase==2 && width==1);
    wire [7:0] external=(id==2) ? 8'hff : (id==0 && inject ? oe<<1 : 8'h00);
    wire [7:0] pads=(oe & dout) | (~oe & external);
    tt_um_haibara_ppe1_cplus dut(.clk(clk),.ena(live),.rst_n(live),.ui_in(input_byte),
        .uio_in(pads),.uio_out(dout),.uio_oe(oe),.uo_out(status));

    // Simulation uses read-only hierarchy references. Yosys connects the same
    // signals to *undriven monitor inputs* after flattening (see taps.ys).
    // None of these taps controls DUT stimulus, selection or test completion.
    wire mon_we,mon_halt,mon_fetch;
    wire [4:0] mon_wa;
    wire [31:0] mon_wd,mon_cpc;
    wire mon_issue;
    wire [31:0] mon_addr;
    wire [3:0] mon_wstrb,mon_snap,mon_valid,mon_fresh,mon_present;
    wire [1:0] mon_wide;
    wire [7:0] mon_fault;
    wire [63:0] mon_payload;
`ifdef SIM_TAPS
    assign mon_we=dut.soc.core[0].genblk1.cpu.cpuregs_write;
    assign mon_wa=dut.soc.core[0].genblk1.cpu.latched_rd;
    assign mon_wd=dut.soc.core[0].genblk1.cpu.cpuregs_wrdata;
    assign mon_cpc=dut.soc.core[0].genblk1.cpu.reg_pc;
    assign mon_halt=dut.soc.core[0].genblk1.cpu.trap;
    assign mon_fetch=dut.soc.core[0].genblk1.cpu.mem_instr;
    assign mon_issue=dut.soc.issue;
    assign mon_addr=dut.soc.a;
    assign mon_wstrb=dut.soc.strb;
    assign mon_wide=dut.soc.wide;
    assign mon_fault=dut.soc.fault;
    assign mon_snap=dut.soc.snapshot;
    assign mon_valid=dut.soc.reader_valid;
    assign mon_fresh=dut.soc.reader_fresh;
    assign mon_payload=dut.soc.reader_data;
    assign mon_present=dut.soc.mail_valid;
`endif

    // Lower contacts are permanently high impedance. Mirror only active
    // drive samples through four upper I/O buffers, one cycle later. Read
    // the physical pad sense pins. They have no connection to DUT inputs.
    reg [3:0] echo=0, echo_oe=0, pad_q, echo_q, enable_q;
    reg [15:0] sampled;
    reg mismatch;
    genvar lane;
    generate for(lane=0;lane<4;lane=lane+1) begin: contacts
        assign uio[lane]=1'bz;
        assign uio[lane+4]=echo_oe[lane] ? echo[lane] : 1'bz;
    end endgenerate
    always @(posedge clk) begin
        echo<=dout[3:0];
        echo_oe<=run ? oe[3:0] : 4'b0;
        pad_q<=uio[7:4];
        echo_q<=echo;
        enable_q<=echo_oe;
        if(init) begin sampled<=0; mismatch<=0; end
        else if(|enable_q) begin
            sampled<=sampled+1'b1;
            if(|((pad_q^echo_q)&enable_q)) mismatch<=1;
        end
    end

    reg [31:0] pulse[0:11];
    reg [31:0] mail[0:3];
    reg [7:0] crc_status,finish_status,errors,reads,writes;
    reg [15:0] first_addr,last_addr;
    reg [3:0] first_strobe;
    reg [1:0] saw_wide;
    reg [23:0] before_cut,after_cut;
    reg [16:0] elapsed;
    wire [31:0] snap1={8'hfe,3'b0,mon_fault[0],mon_present[0],mon_valid[1],
                       mon_fresh[1],mon_snap[1],mon_payload[31:16]};
    wire [31:0] snap2={8'hfe,3'b0,mon_fault[0],mon_present[0],mon_valid[2],
                       mon_fresh[2],mon_snap[2],mon_payload[47:32]};
    integer i;
    always @(posedge clk) begin
        if(init) begin
            for(i=0;i<12;i=i+1)pulse[i]<=0;
            for(i=0;i<4;i=i+1)mail[i]<=0;
            width<=0; last_oe<=0; pulses<=0; drives<=0; phase<=0;
            errors<=0; reads<=0; writes<=0; first_addr<=0; last_addr<=0;
            first_strobe<=0; saw_wide<=0;
            crc_status<=0; finish_status<=0; before_cut<=0; after_cut<=0; elapsed<=0;
        end else begin
            if(state==CHECK) crc_status<=status;
            if(state==LOAD && (oe!=0 || dout!=0)) errors[0]<=1;
            if(state==LOAD && n==4095 && id==15) before_cut<={status,oe,dout};
            if(run) begin
                finish_status<=status;
                elapsed<=n+1'b1;
                if(id==14 && oe!=0) before_cut<={status,oe,dout};
                last_oe<=oe;
                if(oe!=0) begin
                    drives<=drives+1'b1;
                    width<=width+1'b1;
                    if((oe & dout)!=oe || (oe & (oe-1'b1))!=0 || |oe[7:4])errors[1]<=1;
                    if(last_oe!=0 && last_oe!=oe) errors[2]<=1;
                end else if(last_oe!=0) begin
                    if(pulses<12)pulse[pulses[3:0]]<={status,dout,last_oe,width};
                    else errors[3]<=1;
                    width<=0; pulses<=pulses+1'b1;
                    phase<=phase==2 ? 0 : phase+1'b1;
                end
                if(id==1) begin
                    if(mon_snap[1])mail[{!mon_fault[0],1'b0}]<=snap1;
                    if(mon_snap[2])mail[{!mon_fault[0],1'b1}]<=snap2;
                end
                if(id>=3 && id<=12) begin
                    saw_wide<=saw_wide | mon_wide;
                    if(mon_issue && mon_addr>=4096) begin
                        if(reads==0 && writes==0)begin
                            first_addr<=mon_addr[15:0];first_strobe<=mon_wstrb;
                        end
                        last_addr<=mon_addr[15:0];
                        if(mon_wstrb==0)reads<=reads+1'b1;
                        else writes<=writes+1'b1;
                    end
                end
            end
            if(state==DRAIN) begin
                if(n==0)after_cut<={status,oe,dout};
                if(status!=0 || dout!=0 || oe!=0) errors[4]<=1;
            end
        end
    end
    // Cases 16..31 compare JAL/JALR and conditional branch behavior.
    // Capture both writes to x1, the PC at trap, and any data transaction.
    reg [31:0] first_link,last_link,trap_pc;
    reg [7:0] links,unexpected_access,other_write;
    reg stopped;
    always @(posedge clk)begin
        if(init)begin
            first_link<=0; last_link<=0; trap_pc<=0;
            links<=0; stopped<=0; unexpected_access<=0; other_write<=0;
        end else if(run && id[4])begin
            if(mon_we && mon_wa==1)begin
                links<=links+1'b1;
                if(!links) first_link<=mon_wd;
                last_link<=mon_wd;
            end
            if(mon_we && mon_wa>1)other_write<=other_write+1'b1;
            if(mon_issue && !mon_fetch)unexpected_access<=unexpected_access+1'b1;
            if(mon_halt && !stopped)begin stopped<=1; trap_pc<=mon_cpc;end
        end
    end
    wire [255:0] rows[0:3];
    assign rows[0]={24'b0,7'b0,elapsed,after_cut,before_cut,last_addr,sampled,
                    first_addr,writes,reads,4'b0,first_strobe,6'b0,saw_wide,drives,pulses,
                    mismatch,errors[6:0],finish_status,crc_status,3'b0,id,32'h50453130};
    assign rows[1]={pulse[7],pulse[6],pulse[5],pulse[4],pulse[3],pulse[2],pulse[1],pulse[0]};
    assign rows[2]={128'b0,pulse[11],pulse[10],pulse[9],pulse[8]};
    assign rows[3]={other_write,unexpected_access,7'b0,stopped,links,trap_pc,last_link,
                    first_link,mail[3],mail[2],mail[1],mail[0]};
    reg [255:0] reading;
    wire [7:0] shown=busy ? 8'hd1 : answer;
    assign uo=state==LOCK ? 8'bz : shown;
    always @(posedge clk) begin
        reading<=rows[page];
        h1<=ui; h2<=h1; old<=h2[7];
        if(state==LOCK || strobe || busy) watchdog<=0;
        else watchdog<=watchdog+1'b1;
        if(&watchdog)begin state<=LOCK; key<=0; live<=0;end
        else case(state)
            LOCK:begin
                live<=0;
                if(strobe)case(key)
                    0:key<=sym==6'h35 ? 1:0;
                    1:key<=sym==6'h0e ? 2:0;
                    2:key<=sym==6'h29 ? 3:0;
                    3:begin key<=0; if(sym==6'h13)begin state<=LINK;answer<=8'ha6; end end
                endcase
            end
            LINK,REPORT:if(strobe)begin
                if(sym==6'h3e)begin state<=LOCK; key<=0;end
                else if(sym==6'h31)begin state<=CONFIG;answer<=8'h91;end
                else if(state==LINK && sym<16)answer<=(8'h01<<sym[2:0])^{8{sym[3]}};
                else if(state==REPORT && sym>=32 && sym<36)begin page<=sym[1:0];answer<=8'he0|{6'b0,sym[1:0]};end
                else if(state==REPORT && sym<32)answer<=reading[sym[4:0]*8+:8];
            end
            CONFIG:if(strobe)begin
                if(sym<32)begin state<=SETTLE;n<=0;live<=1;id<=sym[4:0];end
                else begin state<=LOCK;key<=0;live<=0;end
            end
            SETTLE:begin
                n<=n+1'b1;
                if(n==31)begin n<=0;state<=LOAD;end
            end
            LOAD:begin
                n<=n+1'b1;
                if(id==15 && n==4095)begin n<=0;live<=0;state<=DRAIN;end
                else if(n==8195)begin n<=0;state<=CHECK;end
            end
            CHECK:begin
                n<=0;
                if(status==8'h51)state<=LAUNCH;
                else begin live<=0;state<=DRAIN;end
            end
            LAUNCH:begin n<=0;state<=RUN;end
            RUN:begin
                n<=n+1'b1;
                if(n==99999 || (id==14 && oe!=0))begin n<=0;live<=0;state<=DRAIN;end
            end
            DRAIN:begin
                n<=n+1'b1;live<=0;
                if(n==15) begin state<=REPORT;answer<=8'hb6;end
            end
            default:begin state<=LOCK;key<=0;live<=0;end
        endcase
    end
endmodule
`default_nettype wire
