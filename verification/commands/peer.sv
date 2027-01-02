// SPDX-License-Identifier: Apache-2.0
// Four independent synchronous masters. frame[31] goes out first. After
// each transfer, hold CS low for HOLD clocks, then drive idle pin levels.
 (* anyconst *) reg [139:0] packets;
 wire [3:0] wrong, missing;
 generate for(i=0;i<4;i=i+1) begin: peer
   localparam LOW=@LOW@, HIGH=4, PERIOD=LOW+HIGH, LEAD=16, HOLD=@HOLD@;
   localparam ORIGIN=START+LEAD, STATUS=ORIGIN+8*PERIOD, READ=ORIGIN+24*PERIOD;
   localparam EARLY=LOW==6 ? 1 : 0;
   wire [31:0] frame=packets[35*i+:32];
   wire [2:0] choice=packets[35*i+32+:3];
   wire [5:0] n=choice==0 ? 7 : choice==1 ? 8 : choice==2 ? 9 :
                choice==3 ? 16 : choice==4 ? 23 : choice==5 ? 24 : choice==6 ? 31 : 32;
   wire [11:0] last=ORIGIN+n*PERIOD;
   wire [11:0] stop=last+HOLD;
   wire [7:0] op=frame[31:24];
   wire [7:0] before_cmd={6'd0,PRE[i],1'b0};
   wire [7:0] after_cmd=(n==8 && op==6) ? 8'd2 :
                        (n==8 && op==4) ? 8'd0 : before_cmd;
   wire is_status=n>=8 && op==5;
   wire is_read=n>=24 && op==3 && frame[23:15]==0;
   wire [7:0] expected=is_status ? before_cmd : oracle[frame[14:8]];
   reg [5:0] index=0;
   reg internal_sck=0;
   reg [4:0] remaining=LEAD+LOW-1;
   wire selected=tick>START && tick<=stop;
   wire sck=selected && index<n && internal_sck;
   wire mosi=selected && index<n && frame[31-index];
   assign pins[3*i+:3]={mosi,sck,!selected};
   wire data=dout[4+i], drive=oe[4+i];
   reg [5:0] sent=0;
   reg [3:0] samples=0;
   reg fail=0;
   reg old_oe=0,old_data=0;
   wire [3:0] status_samples=n>16 ? 8 : n-8;
   wire [3:0] expected_samples=is_status ? status_samples : is_read ? n-24 : 0;
   assign wrong[i]=fail;
   assign missing[i]=sent!=n || samples!=expected_samples || selected || sck || mosi ||
                      drive || xx[i]!=after_cmd || tt[i]!=after_cmd;
   always @(posedge clk) begin
     if(tick==START && (xx[i]!=before_cmd || tt[i]!=before_cmd)) fail<=1;
     if(tick>START && index<n) begin
       if(remaining!=0) remaining<=remaining-1;
       else if(!internal_sck) begin
         internal_sck<=1;
         remaining<=HIGH-1;
         sent<=sent+1'b1;
         if(!selected || tick!=ORIGIN+index*PERIOD+LOW) fail<=1;
       end else begin
         internal_sck<=0;
         index<=index+1'b1;
         remaining<=LOW-1;
       end
     end
     old_oe<=drive;old_data<=data;
     if(old_oe && !drive && data!=old_data) fail<=1;
     if(drive) begin
       if(tick>=stop+@RELEASE@) fail<=1;
       if(is_status) begin
         if(tick<=STATUS || tick>=STATUS+8*PERIOD+6) fail<=1;
       end else if(is_read) begin
         if(tick<=READ || tick>=READ+8*PERIOD+6) fail<=1;
       end else fail<=1;
     end
     for(integer b=0;b<8;b=b+1) begin
       if((is_status && n>8+b && tick==STATUS+b*PERIOD+LOW) ||
          (is_read && n>24+b && tick==READ+b*PERIOD+LOW)) begin
         samples<=samples+1'b1;
         if(sck || remaining!=0 || !selected || index!=(is_status ? 8+b : 24+b)) fail<=1;
       end
       if((is_status && n>8+b && tick>=STATUS+b*PERIOD+LOW-EARLY && tick<=STATUS+b*PERIOD+LOW+1) ||
          (is_read && n>24+b && tick>=READ+b*PERIOD+LOW-EARLY && tick<=READ+b*PERIOD+LOW+1))
         if(!drive || data!=(expected[7-b]^(@MUTATE@))) fail<=1;
     end
   end
 end endgenerate
