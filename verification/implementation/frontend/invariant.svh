// SPDX-License-Identifier: Apache-2.0
// Shared by the standalone unbounded proof and the two-frontend cut.
wire [2:0] load_choice = {instr_lb || instr_lbu, instr_lh || instr_lhu, instr_lw};
wire [2:0] store_choice = {instr_sb, instr_sh, instr_sw};
wire [2:0] shift_choice = {instr_sll || instr_slli, instr_srl || instr_srli, instr_sra || instr_srai};
wire [2:0] result_choice = {latched_is_lu, latched_is_lh, latched_is_lb};

function one3(input [2:0] v);
    begin one3 = v == 1 || v == 2 || v == 4; end
endfunction

wire valid_width = mem_wordsize != 3;
wire decode_safe =
    (|cpu_state && !(|(cpu_state & (cpu_state - 8'b1))) && cpu_state != 16) &&
    (valid_width || (cpu_state == 64 && !mem_valid && !mem_do_rinst &&
                     !mem_do_prefetch && !mem_do_wdata && !mem_do_rdata)) &&
    (cpu_state != 1 || (mem_do_rdata ? one3(result_choice) : one3(load_choice))) &&
    (cpu_state != 2 || mem_do_wdata || one3(store_choice)) &&
    (cpu_state != 4 || one3(shift_choice));
