// SPDX-License-Identifier: Apache-2.0
// V9.2 to V9.3 C. Check MAC pins, TX gap shadow and occupied slots after reset.
`default_nettype none
module compat(input wire clk,rst_n,
    input wire [31:0] polynomial,residue,input wire [7:0] ui,pads);
  (* anyconst *) reg [1:0] mode;
  reg history=0; wire gap_active;
  wire [7:0] uo,oe,dout,a_uo,a_oe,a_dout;
  wire [11:0] length,a_length;
  wire [31:0] rx_crc,a_crc;
  wire [2:0] rn,a_rn;
  wire [1:0] rr,rw,a_rr,a_rw;
  wire [3:0] incoming;
  wire nibbled,terminal,header_error,a_header_error;
  wire [4:0] q[0:3],a_q[0:3];
  wire [4:0] tx[0:3],a_tx[0:3];
  wire [1:0] tw,a_tw;
  wire [1:0] tr,a_tr;
  wire [2:0] tn,a_tn;
  wire [3:0] tx_phase,a_tx_phase;
  wire [3:0] rx_phase,a_rx_phase;
  wire [8:0] idle,a_idle;
  wire [0:0] upper,a_upper;
  wire [0:0] discard,a_discard;
  wire [0:0] underflow,a_underflow;
  wire [1:0] state,a_state;
  wire [3:0] count,a_count;
  wire [6:0] need,a_need;
  wire [31:0] tx_crc,a_tx_crc;
  wire [0:0] receiving,a_receiving;
  wire [0:0] second,a_second;
  wire [0:0] bad,a_bad;
  wire [0:0] dropping,a_dropping;
  wire [0:0] error_seen,a_error_seen;
  wire [1:0] low,a_low;
  mac_stream dut(.clk(clk),.rst_n(rst_n),.mode(mode),
    .polynomial(polynomial),.residue(residue),.ui(ui),.pads(pads),
    .uo(uo),.oe(oe),.dout(dout),.length(length),.rx_crc(rx_crc),
    .header_error(header_error),.rr(rr),.rw(rw),.rn(rn),
    .nibbled(nibbled),.terminal(terminal),.incoming(incoming),
    .tw(tw),
    .tr(tr),
    .tn(tn),
    .tx_phase(tx_phase),
    .rx_phase(rx_phase),
    .idle(idle),.gap_active(gap_active),
    .upper(upper),
    .discard(discard),
    .underflow(underflow),
    .state(state),
    .count(count),
    .need(need),
    .tx_crc(tx_crc),
    .receiving(receiving),
    .second(second),
    .bad(bad),
    .dropping(dropping),
    .error_seen(error_seen),
    .low(low),
    .\tx[0] (tx[0]),
    .\tx[1] (tx[1]),
    .\tx[2] (tx[2]),
    .\tx[3] (tx[3]),
    .\rx[0] (q[0]),.\rx[1] (q[1]),.\rx[2] (q[2]),.\rx[3] (q[3]));
  legacy old(.clk(clk),.rst_n(rst_n),.mode(mode),
    .polynomial(polynomial),.residue(residue),.ui(ui),.pads(pads),
    .uo(a_uo),.oe(a_oe),.dout(a_dout),.length(a_length),.rx_crc(a_crc),
    .header_error(a_header_error),.rr(a_rr),.rw(a_rw),.rn(a_rn),
    .tw(a_tw),
    .tr(a_tr),
    .tn(a_tn),
    .tx_phase(a_tx_phase),
    .rx_phase(a_rx_phase),
    .idle(a_idle),
    .upper(a_upper),
    .discard(a_discard),
    .underflow(a_underflow),
    .state(a_state),
    .count(a_count),
    .need(a_need),
    .tx_crc(a_tx_crc),
    .receiving(a_receiving),
    .second(a_second),
    .bad(a_bad),
    .dropping(a_dropping),
    .error_seen(a_error_seen),
    .low(a_low),
    .\tx[0] (a_tx[0]),
    .\tx[1] (a_tx[1]),
    .\tx[2] (a_tx[2]),
    .\tx[3] (a_tx[3]),
    .\rx[0] (a_q[0]),.\rx[1] (a_q[1]),.\rx[2] (a_q[2]),.\rx[3] (a_q[3]));
  always @(posedge clk) begin
    if(!history) assume(!rst_n);
    history<=1;
    if(history)begin
      assert({oe,dout,uo}=={a_oe,a_dout,a_uo});
      assert({length,rx_crc,header_error}=={a_length,a_crc,a_header_error});
    end
  end
  always @(posedge clk) if(history) begin
    assert(tw==a_tw);
    assert(tr==a_tr);
    assert(tn==a_tn);
    assert(tx_phase==a_tx_phase);
    assert(rx_phase==a_rx_phase);
    assert(idle==a_idle);
    assert(gap_active==(|idle));
    assert(upper==a_upper);
    assert(discard==a_discard);
    assert(underflow==a_underflow);
    assert(state==a_state);
    assert(count==a_count);
    assert(need==a_need);
    assert(tx_crc==a_tx_crc);
    assert(receiving==a_receiving);
    assert(second==a_second);
    assert(bad==a_bad);
    assert(dropping==a_dropping);
    assert(error_seen==a_error_seen);
    assert(low==a_low);
    if(!mode[1])assert(state==0);
    assert({rn,rr,rw}=={a_rn,a_rr,a_rw});
    assert(rn<=4);
    assert(rr+rn[1:0]==rw);
    assert(tn<=4);
    assert(tr+tn[1:0]==tw);
    assert({oe,dout,uo[7],uo[5:4]}=={a_oe,a_dout,a_uo[7],a_uo[5:4]});
    assert(uo[1:0]==a_uo[1:0]);
    if(!dout[3])assert(uo[3:0]==a_uo[3:0]);
  end
  for(genvar i=0;i<4;i=i+1)begin
    wire [1:0] dist_from_tx=i-tr;
    always @(posedge clk) if(history && dist_from_tx<tn) assert(tx[i]==a_tx[i]);
    wire [1:0] dist_from_head=i-rr;
    always @(posedge clk) if(history && dist_from_head<rn) begin
      assert(q[i][4]==a_q[i][4]);
      assert(q[i][1:0]==a_q[i][1:0]);
      assert(q[i]==a_q[i]);
    end
  end
endmodule
`default_nettype wire
