// SPDX-License-Identifier: Apache-2.0
// Private ACZ702 fixture. Four mode-0 SPI masters, synchronous to the board clock.
// No production source is modified. The expected-data ROM has no DUT-facing fanout.
`default_nettype none
module rate_lane #(parameter L=0)(
 input wire clk, init, start, commit,
 input wire [31:0] setting, input wire [20:0] seqno, input wire [7:0] seed,
 input wire data, enabled, pad, input wire invert_check,
 output reg sck, output wire mosi, output reg done,
 output wire [511:0] report, output wire bad, output wire earlybad,
 output wire sample_pulse, output wire [6:0] address,output wire [7:0] captured);
 wire [3:0] lo=setting[3:0], hi=setting[7:4];
 wire [7:0] frac=setting[15:8];
 wire [8:0] lead=setting[24:16];
 wire [7:0] phase=seqno[15:8]+seed+setting[31:25];
 wire [6:0] rawaddr={seqno[1:0],5'b0}-seqno[6:0]+(3*L)+seed[6:0]+seqno[20:17]*(2*L+1);
 assign address=(L<2) ? rawaddr : (rawaddr & 7'h03);
 reg [7:0] lut[0:127];
 initial $readmemh("table.hex",lut);
 reg [7:0] reference;
 always @(posedge clk) reference<=lut[address];

 // On the selection edge, the first low segment starts after a programmable lead.
 // Every later low and high length is the specified integer plus any carry.
 reg [7:0] acc;
 reg [9:0] left;
 reg [5:0] pos;
 reg [23:0] command;
 reg [4:0] duration;
 reg active;
 assign mosi=command[23];
 wire [8:0] initial_sum={1'b0,phase}+{1'b0,frac};
 wire [8:0] phase_sum={1'b0,acc}+{1'b0,frac};
 wire [4:0] initial_period={1'b0,lo}+initial_sum[8];
 wire [4:0] next_period={1'b0,(sck ? lo : hi)}+phase_sum[8];
 wire rise=active && left==0 && !sck;
 wire fall=active && left==0 && sck;
 assign sample_pulse=rise && pos>=24;
 always @(posedge clk) begin
   if(init) begin
     done<=0;active<=0;sck<=0;left<=0;command<=0;pos<=0;acc<=0;duration<=0;
   end else if(start) begin
     done<=0;active<=1;sck<=0;pos<=0;
     command<={8'h03,9'b0,address};
     left<=lead+initial_period+seqno[7]-1'b1;
     duration<=initial_period;acc<=initial_sum[7:0];
   end else if(active) begin
     if(left!=0) left<=left-1'b1;
     else begin
       acc<=phase_sum[7:0];
       left<=next_period-1'b1;
       duration<=next_period;
       sck<=!sck;
       if(sck) begin
         command<={command[22:0],1'b0};
         pos<=pos+1'b1;
         if(pos==31) begin done<=1;active<=0;end
       end
     end
   end
 end

 // Free-running samples. The nominal sample is on the edge launching SCK high.
 // The prior sample is 20 ns earlier. The following sample is 20 ns later.
 reg raw_q,pad_q,oe_q,prior_pad,prior_oe,prior_raw,read_q,cmd_q;
 reg [7:0] got, external_bits, oe_bits, early_bits, late_bits;
 assign captured=external_bits;
 reg cmd_enable,early_oe_fail,late_oe_fail,early_internal_fail,late_internal_fail;
 always @(posedge clk) begin
   raw_q<=data;pad_q<=pad;oe_q<=enabled;
   prior_pad<=pad_q;prior_oe<=oe_q;prior_raw<=raw_q;
   read_q<=sample_pulse;cmd_q<=rise && pos<24;
   if(init || start) begin
     got<=0;external_bits<=0;oe_bits<=0;early_bits<=0;late_bits<=0;
     cmd_enable<=0;early_oe_fail<=0;late_oe_fail<=0;
     early_internal_fail<=0;late_internal_fail<=0;
   end else begin
     if(cmd_q && oe_q) cmd_enable<=1;
     if(read_q) begin
       got<={got[6:0],raw_q};
       external_bits<={external_bits[6:0],pad_q};
       oe_bits<={oe_bits[6:0],oe_q};
       early_bits<={early_bits[6:0],prior_pad};
       late_bits<={late_bits[6:0],pad};
       if(!prior_oe) early_oe_fail<=1;
       if(!enabled) late_oe_fail<=1;
       if(prior_raw!=raw_q)early_internal_fail<=1;
       if(data!=raw_q)late_internal_fail<=1;
     end
   end
 end
 wire [7:0] want=reference^{7'b0,(invert_check && seqno==13)};
 wire wrong=got!=want, pad_bad=external_bits!=want, oe_bad=oe_bits!=8'hff;
 wire before_bad=early_bits!=want || early_oe_fail || early_internal_fail;
 wire after_bad=late_bits!=want || late_oe_fail || late_internal_fail;
 wire release_bad=enabled;
 assign bad=wrong || pad_bad || oe_bad || cmd_enable || after_bad || release_bad;
 assign earlybad=bad || before_bad;
 reg [31:0] errors, raw_errors, pad_errors, setup_errors, post_errors, enable_errors;
 reg [31:0] cmd_errors,release_errors,signature,first_bad,first_data,last_data;
 reg [31:0] pulses, ticks, high_ticks, first_extra;
 wire [31:0] evidence={want,oe_bits,got,external_bits};
 wire [31:0] sigword={1'b0,address,oe_bits,got,external_bits};
 always @(posedge clk) begin
   if(init) begin
     errors<=0;raw_errors<=0;pad_errors<=0;setup_errors<=0;post_errors<=0;enable_errors<=0;
     cmd_errors<=0;release_errors<=0;signature<=32'h31415926;first_bad<=32'hffffffff;
     first_data<=0;last_data<=0;pulses<=0;ticks<=0;high_ticks<=0;first_extra<=0;
   end else begin
     if(rise)pulses<=pulses+1'b1;
     if(rise || fall)ticks<=ticks+duration;
     if(fall) high_ticks<=high_ticks+duration;
     if(commit)begin
       if(bad) errors<=errors+1'b1;
       if(wrong)raw_errors<=raw_errors+1'b1;
       if(pad_bad)pad_errors<=pad_errors+1'b1;
       if(before_bad)setup_errors<=setup_errors+1'b1;
       if(after_bad)post_errors<=post_errors+1'b1;
       if(oe_bad)enable_errors<=enable_errors+1'b1;
       if(cmd_enable)cmd_errors<=cmd_errors+1'b1;
       if(release_bad)release_errors<=release_errors+1'b1;
       signature<={signature[30:0],1'b0}^(signature[31]?32'h04c11db7:0)^sigword;
       last_data<=evidence;
       if(bad && first_bad[31])begin
         first_bad<={11'b0,seqno};
         first_data<=evidence;
         first_extra<={1'b0,address,early_bits,late_bits,1'b0,release_bad,cmd_enable,oe_bad,after_bad,before_bad,pad_bad,wrong};
       end
     end
   end
 end
 assign report={first_extra,high_ticks,ticks,pulses,last_data,first_data,first_bad,signature,
                release_errors,cmd_errors,enable_errors,post_errors,setup_errors,pad_errors,raw_errors,errors};
endmodule

module board(input wire clk,input wire [7:0] ui,output wire [7:0] uo,inout wire [7:0] uio);
 localparam LOCK=0,LINK=1,SHIFT=2,ARM=3,PREP=4,LOAD=5,CHECK=6,LAUNCH=7,
            WARM=8,START=9,TRANSFER=10,TAIL=11,GAP=12,COMMIT=13,REPORT=14,ERROR=15;
 reg [3:0] state=LOCK;
 reg [1:0] key=0;
 reg [7:0] answer=0;
 reg [31:0] timeout_count=0;
 (* ASYNC_REG="TRUE" *) reg [7:0] h1=0,h2=0;
 reg old=0;
 wire strobe=h2[7] && !old && h2[3];
 wire [5:0] sym={h2[6:4],h2[2:0]};
 reg [159:0] recipe=0;
 reg [5:0] loaded=0;
 reg [3:0] page=0;
 wire [4:0] exponent=recipe[132:128];
 wire [7:0] seed=recipe[143:136];
 wire [3:0] invert=recipe[147:144];
 wire [21:0] groups=22'b1<<exponent;
 wire [3:0] config_ok;
 reg [7:0] rom[0:8195];
 initial $readmemh("boot.hex",rom);
 reg [7:0] rom_q=0;
 reg [16:0] n=0;
 always @(posedge clk) rom_q<=rom[state==LOAD && n<8195 ? (n[13:0]+1'b1):14'b0];

 // Registered selection is mandatory. In particular never decode live from state.
 (* KEEP="TRUE", DONT_TOUCH="TRUE" *) reg live=0;
 reg selected=0;
 reg run_spi=0;
 wire [3:0] sck,mosi;
 wire [11:0] stimulus={mosi[3],sck[3],!selected,mosi[2],sck[2],!selected,
                       mosi[1],sck[1],!selected,mosi[0],sck[0],!selected};
 wire [7:0] ui_dut=run_spi ? stimulus[7:0] : state==LOAD ? rom_q :
                    (state==LAUNCH ? 8'h40 : 8'h00);
 wire [7:0] oe,dout,status;
 wire [7:0] pads_dut={uio[7:4],stimulus[11:8]};
 tt_um_haibara_ppe1_cplus dut(.clk(clk),.ena(live),.rst_n(live),.ui_in(ui_dut),
    .uio_in(pads_dut),.uio_out(dout),.uio_oe(oe),.uo_out(status));

 reg [21:0] completed=0;
 wire init=state==PREP;
 wire start=state==START;
 wire commit=state==COMMIT;
 wire [3:0] done,bad,earlybad,sample_pulse;
 wire [511:0] records[0:3];
 wire [6:0] lane_address[0:3];
 wire [255:0] pages[0:9];
 // Hardware trace RAM taps the physical pad shift registers. The reference
 // and expected-data comparisons have no connection to the write data.
 wire [31:0] captured;
 (* ram_style="block" *) reg [31:0] trace_mem[0:16383];
 reg [16:0] cursor=0;
 reg playing=0;
 reg [31:0] trace_q;
 always @(posedge clk) begin
    if(commit && completed<16384)trace_mem[completed[13:0]]<=captured;
    trace_q<=trace_mem[cursor[15:2]];
 end
 genvar i;
 generate for(i=0;i<4;i=i+1)begin:masters
    wire [31:0] setting=recipe[32*i+:32];
    assign config_ok[i]=setting[3:0]>=1 && setting[3:0]<=12 && setting[7:4]>=1 &&
               setting[7:4]<=12 && setting[24:16]>=8 && setting[24:16]<=480;
    // The four pad sense lines are read from real IOBUF.O pins.
    assign uio[i+4]=(run_spi && oe[i+4]) ? dout[i+4] : 1'bz;
    rate_lane #(.L(i)) peer(.clk(clk),.init(init),.start(start),.commit(commit),
      .setting(setting),.seqno(completed[20:0]),.seed(seed),.invert_check(invert[i]),
      .data(dout[4+i]),.enabled(oe[4+i]),.pad(uio[4+i]),.sck(sck[i]),.mosi(mosi[i]),.done(done[i]),
      .report(records[i]),.bad(bad[i]),.earlybad(earlybad[i]),.sample_pulse(sample_pulse[i]),
      .address(lane_address[i]),.captured(captured[8*i+:8]));
    assign pages[2+2*i]=records[i][255:0];
    assign pages[3+2*i]=records[i][511:256];
 end endgenerate
 reg [31:0] overlap=0,shared=0,elapsed=0,any_bad=0,any_early=0,duration=0;
 reg [7:0] crc_status=0,after_boot=0,flags=0;
 reg overlap_this=0;
 reg [31:0] selected_ticks=0;
 wire [31:0] completed32={10'b0,completed};
 assign pages[0]={any_early,any_bad,elapsed,shared,overlap,completed32,10'b0,groups,32'hb6010424};
 assign pages[1]={selected_ticks,duration,8'h02,flags,after_boot,crc_status,recipe};
 reg [255:0] page_q;
 always @(posedge clk) begin
   if(page<10)page_q<=pages[page];
   else page_q<=0;
 end

 // Full group overlap and exact joint samples have distinct meanings when the
 // generators use different frequencies. These counters do not drive traffic.
 always @(posedge clk)begin
   if(init)begin
     completed<=0;overlap<=0;shared<=0;elapsed<=0;any_bad<=0;any_early<=0;
     flags<=0;overlap_this<=0;selected_ticks<=0;duration<=0;crc_status<=0;after_boot<=0;
   end else begin
     if(state>=LOAD && state<=COMMIT)duration<=duration+1'b1;
     if(state==CHECK)crc_status<=status;
     if(state==WARM && n==65535)after_boot<=status;
     if(state>=START && state<=COMMIT) begin
       elapsed<=elapsed+1'b1;
       if(selected) selected_ticks<=selected_ticks+1'b1;
       if(oe[3:0]!=0)flags[0]<=1;
       if(status!=0)flags[1]<=1;
       if(uio[3:0]!=0)flags[2]<=1;
       if(start)overlap_this<=0;
       if(selected && (&oe[7:4]))begin
         overlap_this<=1;
         if(&sample_pulse)shared<=shared+1'b1;
       end
       if(commit)begin
         completed<=completed+1'b1;
         if(overlap_this)overlap<=overlap+1'b1;
         if(|bad)any_bad<=any_bad+1'b1;
         if(|earlybad)any_early<=any_early+1'b1;
       end
     end
   end
 end
 wire busy=(state>=PREP && state<=COMMIT);
 // Receiver telemetry only. UO0 tracks the common select interval.
 // UO[5:2] toggles one 20 ns tick after each SCK rise. UO6 tags frames,
 // least-significant bit first, over every other marker on lane zero.
 // Pi never sends these signals and the DUT is unaffected.
 reg [3:0] prior_sck=0, markers=0;
 reg [15:0] tag=0;
 wire [3:0] rose=sck & ~prior_sck;
 always @(posedge clk)begin
    prior_sck<=sck;
    if(start)begin
      prior_sck<=0;markers<=0;tag<=completed[15:0];
    end else if(selected)begin
      markers<=markers ^ rose;
      if(rose[0] && markers[0])tag<={1'b0,tag[15:1]};
    end else begin markers<=0;tag<=0;end
 end
 wire [7:0] live_status={1'b1,tag[0],markers,1'b0,selected};
 wire [7:0] shown=busy ? live_status : answer;
 assign uo=(state!=LOCK) ? shown : 8'bz;
 always @(posedge clk)begin
    h1<=ui;h2<=h1;old<=h2[7];
    if(state==LOCK || (!busy && strobe) || state==PREP)timeout_count<=0;
    else timeout_count<=timeout_count+1'b1;
    if((&timeout_count) || (!busy && timeout_count[29] && !timeout_count[31] && !timeout_count[30]))begin
      state<=LOCK;key<=0;live<=0;run_spi<=0;selected<=0;
    end else case(state)
      LOCK:begin
        live<=0;selected<=0;run_spi<=0;playing<=0;cursor<=0;
        if(strobe)case(key)
          0:key<=sym==6'h35 ? 1:0;
          1:key<=sym==6'h0e ? 2:0;
          2:key<=sym==6'h29 ? 3:0;
          3:begin key<=0;if(sym==6'h13)begin state<=LINK;answer<=8'ha6;end end
        endcase
      end
      LINK,REPORT,ERROR:begin
        if(strobe)begin
          if(sym==6'h3e)begin state<=LOCK;key<=0;end
          else if(state==REPORT && sym==6'h32 && !playing && completed<=16384)begin
            playing<=1;cursor<=0;answer<=8'he4;
          end else if(state==REPORT && playing)begin
            if(sym==6'h33)begin
              playing<=0;answer<=(cursor==(completed<<2)) ? 8'hb6 : 8'h76;
            end else if(sym==0 && cursor<(completed<<2))begin
              answer<=trace_q[cursor[1:0]*8+:8];cursor<=cursor+1'b1;
            end else answer<=8'h77;
          end else if(sym==6'h31)begin state<=SHIFT;loaded<=0;recipe<=0;answer<=8'h91;end
          else if(state==LINK && sym<16)answer<=(8'h01<<sym[2:0])^{8{sym[3]}};
          else if(state==REPORT && sym>=32 && sym<42)begin page<=sym[3:0];answer<=8'he0|sym[3:0];end
          else if(state==REPORT && sym<32)answer<=page_q[sym[4:0]*8+:8];
        end
      end
      SHIFT:if(strobe)begin
        if(sym<16)begin
          recipe<={recipe[155:0],sym[3:0]};loaded<=loaded+1'b1;
          if(loaded==39)begin state<=ARM;answer<=8'h92;end
        end else if(sym==6'h3e)state<=LOCK;
      end
      ARM:if(strobe)begin
        if(sym==6'h21)begin
          if((&config_ok) && exponent>=7 && exponent<=21 && recipe[159:148]==12'h5d2)begin
            state<=PREP;n<=0;live<=1;answer<=8'hd1;
          end else begin state<=ERROR;answer<=8'h71;end
        end else if(sym==6'h3e)state<=LOCK;
      end
      PREP:begin
        n<=n+1'b1;
        if(n==31)begin state<=LOAD;n<=0;end
      end
      LOAD:begin
        n<=n+1'b1;
        if(n==8195)begin state<=CHECK;n<=0;end
      end
      CHECK:begin
        n<=n+1'b1;
        if(n==7)begin
          if(status==8'h51)begin state<=LAUNCH;n<=0;end
          else begin state<=ERROR;answer<=8'h72;live<=0;end
        end
      end
      LAUNCH:begin state<=WARM;run_spi<=1;n<=0;end
      WARM:begin
        n<=n+1'b1;
        if(n==65535)begin
          if(status==0 && oe==0)state<=START;
          else begin state<=ERROR;answer<=8'h73;live<=0;run_spi<=0;end
        end
      end
      START:begin selected<=1;state<=TRANSFER;end
      TRANSFER:if(&done)begin state<=TAIL;n<=0;end
      TAIL:begin
        n<=n+1'b1;
        if(n==7)begin state<=GAP;selected<=0;n<=0;end
      end
      GAP:begin
        n<=n+1'b1;
        if(n==(31+completed[16]))state<=COMMIT;
      end
      COMMIT:begin
        if((completed+1'b1)==groups)begin
          state<=REPORT;answer<=8'hb6;live<=0;run_spi<=0;timeout_count<=0;
        end else state<=START;
      end
      default:begin state<=LOCK;live<=0;selected<=0;run_spi<=0;end
    endcase
 end
endmodule
`default_nettype wire
