// A separate queue model shifts bytes towards the front on a pop. The RTL
// rotates two physical slots. Prove both representations preserve order.
reg [1:0] ref_tc, ref_rc;
reg [7:0] ref_t0, ref_t1, ref_r0, ref_r1;
always @(posedge clk) begin
    if (context_flush) begin
        ref_tc <= 0;
        ref_rc <= 0;
    end else begin
        case ({tx_push, tx_get})
            2'b10: begin
                if (ref_tc == 0) ref_t0 <= arg[7:0];
                else ref_t1 <= arg[7:0];
                ref_tc <= ref_tc + 2'd1;
            end
            2'b01: begin ref_t0 <= ref_t1; ref_tc <= ref_tc - 2'd1; end
            2'b11: ref_t0 <= arg[7:0];
            default: ;
        endcase
        case ({rx_put, rx_pop})
            2'b10: begin
                if (ref_rc == 0) ref_r0 <= rx;
                else ref_r1 <= rx;
                ref_rc <= ref_rc + 2'd1;
            end
            2'b01: begin ref_r0 <= ref_r1; ref_rc <= ref_rc - 2'd1; end
            2'b11: ref_r0 <= rx;
            default: ;
        endcase
    end
    if (history[0]) begin
        assert(tx_count == ref_tc && tx_count <= 2);
        assert(rx_count == ref_rc && rx_count <= 2);
        if (tx_count > 0) assert(tx_head == ref_t0);
        if (tx_count == 2) assert((tx_rd ? tx_a : tx_b) == ref_t1);
        if (rx_count > 0) assert(fifo_head == ref_r0);
        else assert(fifo_head == 0);
        if (rx_count == 2) assert((rx_rd ? rx_a : rx_b) == ref_r1);
`ifdef PPE_V4C
        assert(fifo_status == {sealed,stop_requested,ref_tc,ref_rc,(ref_tc < 2 && !fault),(ref_rc != 0)});
`elsif PPE_V4B
        assert(fifo_status == {1'b0,stop_requested, ref_tc, ref_rc, (ref_tc < 2 && !fault), (ref_rc != 0)});
`else
        assert(fifo_status == {2'b00, ref_tc, ref_rc, (ref_tc < 2), (ref_rc != 0)});
`endif
        assert(tx_push == (rst_n && !fault && cmd_valid && cmd == C_TXPUSH &&
                           arg <= 255 && ref_tc < 2));
        assert(rx_pop == (rst_n &&
`ifndef PPE_V4B
                          !fault &&
`endif
                          cmd_valid && cmd == C_RXPOP &&
                          arg == 0 && ref_rc != 0));
        assert(tx_get == (execute && op == I_QUEUE && !imm[11] && ref_tc != 0));
        assert(rx_put == (execute && op == I_QUEUE && imm[11] && ref_rc < 2));
        if (tx_get && tx_push) assert(ref_tc == 1);
        if (rx_put && rx_pop) assert(ref_rc == 1);
        if ($past(tx_get)) assert(tx == $past(ref_t0));
        if ($past(fault && !context_flush && !rx_pop)) assert($stable({tx_count, rx_count, fifo_head}));
        cover($past(tx_push && tx_get) && tx_count == 1);
        cover($past(rx_pop && rx_put) && rx_count == 1);
        cover($past(rx_count == 2 && rx_pop) && rx_count == 1);
        cover($past(tx_count == 2 && tx_get) && tx_count == 1);
        cover($past(execute && op == I_QUEUE && !queue_ready && queue_expired) && fault);
        cover($past(execute && op == I_QUEUE && !queue_ready && queue_forever && tx_push)
              && tx_get);
    end
end
