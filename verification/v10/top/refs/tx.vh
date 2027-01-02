// SPDX-License-Identifier: Apache-2.0
// Independent TX observer. The frame cursor counts nibbles and saturates
// during long body frames. Frame check sequence values are out of scope.
reg m_seen=0;
reg [19:0] m_q;
reg [2:0] m_n;
reg [4:0] m_tick;
reg [8:0] m_wait;
reg [7:0] m_pos;
reg m_pad, m_lost, m_drop;
wire m_hw=mode[1];
wire [4:0] m_span=mode[0]?2:20;
wire [8:0] m_gap=mode[0]?48:480;
wire m_hi=m_tick>=(m_span>>1);
wire m_pre=m_hw && m_pos<16;
wire m_tail=m_hw && m_pos>=137;
wire m_body=!m_pre && !m_tail && !m_pad;
wire m_active=m_wait==0 && (m_n!=0 || m_pad || m_tail);
wire m_end=m_active && m_tick==m_span-1;
wire m_take=m_n<4 && ui[4] && !m_drop;
wire m_retire=m_end && m_body;
wire m_short=m_retire && !m_q[4] && m_n==1 && !m_take;
wire [3:0] m_word=m_pre ? (m_pos==15 ? 4'hd : 4'h5) : m_pad ? 4'd0 : m_q[3:0];
wire [1:0] m_out=m_hi ? m_word[3:2] : m_word[1:0];
reg [24:0] m_next;
always @* begin
  m_next={5'b0,m_q};
  if(m_take) m_next[5*m_n+:5]={ui[7],ui[3:0]};
end

always @(posedge clk) begin
  m_seen<=1;
  if(!m_seen) assume(!rst_n);
  if(m_seen && rst_n && $past(rst_n)) assume(mode==$past(mode));
  if(!rst_n) begin
    m_q<=0; m_n<=0; m_tick<=0; m_wait<=0; m_pos<=0;
    m_pad<=0; m_lost<=0; m_drop<=0;
  end else begin
    m_n<=m_n+m_take-m_retire;
    m_q<=m_retire ? m_next[24:5] : m_next[19:0];
    if(m_drop && ui[4] && ui[7]) m_drop<=0;
    if(m_wait>0) m_wait<=m_wait-1;
    if(m_active) m_tick<=m_end ? 0 : m_tick+1;
    if(m_end) begin
      if(m_short || (!m_hw && m_q[4]) || m_pos==144) begin
        m_pos<=0; m_wait<=m_gap;
        if(m_short) begin m_lost<=1; m_drop<=1; end
      end else if(m_hw) begin
        if(m_pre || m_tail) m_pos<=m_pos+1;
        else if(m_pad || m_q[4]) begin
          if(m_pos>=135) begin m_pos<=137; m_pad<=0; end
          else begin m_pos<=m_pos+1; m_pad<=1; end
        end else if(m_pos<136) m_pos<=m_pos+1;
      end
    end
  end

  if(m_seen && rst_n) begin
    assert(oe==8'h0f && uo[7]==m_lost && uo[4]==(m_n<4));
    assert(dout[2]==m_active);
    if(!m_active) assert(dout[1:0]==0);
    if(m_active && !m_tail) assert(dout[1:0]==m_out);
    assert(m_n<=4 && m_n==tn && tw==tr+m_n[1:0]);
    assert(m_wait<=m_gap && m_wait==idle && gap_active==(m_wait!=0));
    assert(m_tick<m_span && upper==m_hi);
    assert(tx_phase==(m_hi ? m_tick-(m_span>>1) : m_tick));
    assert(m_pos<=144 && (m_hw || m_pos==0));
    assert(!m_pad || (m_hw && m_pos>=17 && m_pos<136));
    assert(!m_wait || m_pos==0);
    assert(!m_drop || (m_lost && m_n==0 && m_pos==0));
    assert(m_drop==discard);
    if(m_tick!=0 || m_pos!=0) assert(m_active);
    if(m_pre || !m_hw) assert(state==PRE && count==m_pos);
    if(m_tail) assert(state==FCS && count==m_pos-137);
    if(m_hw && !m_pre && !m_tail) begin
      assert(state==(m_pad ? PAD : BODY) && count==0);
      assert(need==136-m_pos);
    end
    cover(mode==3 && m_short);
    cover(mode==1 && m_lost && !m_drop && m_active);
    cover(mode==0 && m_retire && m_take);
    cover(mode==2 && m_hi && m_pre && m_active);
    cover(mode==3 && m_pad && m_active);
  end
end

genvar mi;
generate for(mi=0;mi<4;mi=mi+1) begin: qobs
  wire [1:0] midx=tr+mi;
  always @(posedge clk) if(m_seen && rst_n && mi<m_n)
    assert(tx[midx]==m_q[mi*5+:5]);
end endgenerate
