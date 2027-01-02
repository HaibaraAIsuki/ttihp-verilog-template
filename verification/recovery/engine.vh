// SPDX-License-Identifier: Apache-2.0
    // Upper bound to slot 3 once the synchronized pins stay at idle.
    // Guarded instructions redirect to slot 1. The disarmed latch path
    // at 23 can require twelve clocks. No data-dependent timing assumption.
    function automatic [3:0] budget(input [8:0] slot);
       case (slot)
          1: budget=2;
          2: budget=1;
          3: budget=0;
          4: budget=4;
          18: budget=4;
          19: budget=3;
          21: budget=11;
          22: budget=3;
          23: budget=12;
          24: budget=10;
          25: budget=9;
          26: budget=8;
          27: budget=7;
          28: budget=6;
          29: budget=5;
          30,32,34: budget=3;
          31,33: budget=4;
          default: budget=3;
       endcase
    endfunction
    // These are checked predicates, never constraints on the DUT or the peer.
    reg [7:0] expected_x;
    reg observed=0, left_wait=0;
    always @(posedge clk) begin
        observed <= 1;
        expected_x <= pc==31 ? 2 : pc==33 ? 0 : x;
        if (pc!=3) left_wait <= 1;
    end
    wire counted = (pc>=6 && pc<=9) || (pc>=11 && pc<=16) || (pc>=35 && pc<=39) ||
                   (pc>=50 && pc<=53) || (pc>=62 && pc<=65);
    wire guarded = (pc>=5 && pc<=17) || pc==20 || pc>=35;
    assign closed = (!observed || x==expected_x) &&
         (!left_wait || pc!=3 || tx==x) &&
         running && sealed && !fault && !done && profile && fixed_window && !link_valid &&
         !stop_requested && length==256 && base==0 && last==98 && pc>=1 && pc<=98 &&
         open_drain==0 && filter_enable==0 && tx_count==0 && rx_count==0 &&
         (tbl_op ? (pc==57 || pc==69) : word_q==image[pc[7:0]]) &&
         (pc==18 || guard_en==guarded) &&
         (!guard_en || (guard_lane==0 && guard_level && guard_pc==1)) &&
         (!counted || count!=0) &&
         drive_value[2:0]==0 && drive_enable[2:0]==0 &&
         (!drive_enable[3] || pc==1 || pc==59 || pc==71 || (pc>=74 && pc<=97)) &&
         first[0]==cs0 && synchronized[0]==cs1 &&
         (!cs2 || !drive_enable[3] || pc==1) &&
         (idle_count<1 || first==9) &&
         (idle_count<2 || (synchronized==9 &&
            {1'b0,idle_count}+{1'b0,budget(pc)}<=5'd14));
