// SPDX-License-Identifier: Apache-2.0
// Activate at the first synchronous CPU reset. Do not restrict later inputs.
reg case_seen = 0;
always @(posedge clk) begin
    if (!case_seen) assume(!resetn);
    case_seen <= 1;
    if (case_seen) begin
        assert(decode_safe);
        if (cpu_state == cpu_state_ldmem && !mem_do_prefetch && mem_done)
            assert(mem_do_rdata && $onehot(result_choice));
        if (resetn) begin
            for (integer j = 0; j < 3; j = j + 1) begin
                cover(cpu_state == cpu_state_ldmem && !mem_do_rdata && load_choice[j]);
                cover(cpu_state == cpu_state_stmem && !mem_do_wdata && store_choice[j]);
                cover(cpu_state == cpu_state_shift && shift_choice[j]);
                cover(cpu_state == cpu_state_ldmem && !mem_do_prefetch && mem_done && result_choice[j]);
            end
            cover(!valid_width);
        end
    end
end
