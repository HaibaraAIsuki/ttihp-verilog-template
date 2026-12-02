// Real TT top with a virtual 4-wire cable, serial host and edge recorder.
// This module is FPGA-only; the ASIC file list excludes the fixture.
// SPDX-License-Identifier: Apache-2.0
`default_nettype none
module harness(input wire clk, strobe, input wire [31:0] request,
               output reg [31:0] response, input wire [7:0] async_symbol,
               output wire [7:0] sampled_pins, input wire [1:0] survey, input wire [4:0] wire_host, input wire raw_pulse);
    wire [3:0] opcode = request[31:28];
    wire reset_fixture = strobe && opcode == 1;
    (* ASYNC_REG="TRUE" *) reg [1:0] survey_meta, survey_sync;
    reg [1:0] survey_prev;
    reg [31:0] survey_clocks, survey_scl_low, survey_sda_low;
    reg [15:0] survey_scl_edges, survey_sda_edges;
    always @(posedge clk) begin
        survey_meta<=survey;
        survey_sync<=survey_meta;
        survey_prev<=survey_sync;
        if (reset_fixture || (strobe && opcode==13)) begin
            survey_clocks<=0; survey_scl_low<=0; survey_sda_low<=0;
            survey_scl_edges<=0; survey_sda_edges<=0;
        end else begin
            if (!(&survey_clocks)) survey_clocks<=survey_clocks+1'b1;
            if (!survey_sync[0] && !(&survey_scl_low)) survey_scl_low<=survey_scl_low+1'b1;
            if (!survey_sync[1] && !(&survey_sda_low)) survey_sda_low<=survey_sda_low+1'b1;
            if (survey_prev[0]!=survey_sync[0] && !(&survey_scl_edges))
                survey_scl_edges<=survey_scl_edges+1'b1;
            if (survey_prev[1]!=survey_sync[1] && !(&survey_sda_edges))
                survey_sda_edges<=survey_sda_edges+1'b1;
        end
    end
    reg [4:0] reset_count = 16;
    reg ena = 1;
    wire [7:0] uo, out, oe;
    wire [3:0] pins, peer_drive, peer_value, script_drive, script_value, target_drive, target_value;
    reg async_enable=0, async_host=0, onewire_enable=0;
    wire onewire_pull;
    wire [31:0] onewire_state;
    wire set_target=strobe && opcode==10 && request[27:24]==0;
    always @(posedge clk)
        if(reset_fixture) onewire_enable<=0;
        else if(set_target) onewire_enable<=request[3:0]==5;
    onewire_target rom_device(.clk(clk),.reset(reset_fixture),.clear(set_target),
        .selected(onewire_enable),.dq(pins[0]),.write_reg(request[27:24]),
        .write(strobe && opcode==10),.arg(request[23:0]),.pull_low(onewire_pull),
        .state_word(onewire_state));
    wire [4:0] external_host = wire_host;
    reg raw_enable=0, raw_idle=0;
    reg [1:0] raw_lane=0;
    always @(posedge clk) begin
        if(reset_fixture) raw_enable<=0;
        else if(set_target) begin
            raw_enable<=request[3:0]==6;
            raw_lane<=request[5:4];
            raw_idle<=request[6];
        end
    end
    wire [3:0] raw_mask=raw_enable ? (4'b0001<<raw_lane) : 4'b0;
    wire [3:0] raw_value={4{raw_idle ^ raw_pulse}};
    wire [3:0] async_drive=async_enable ? async_symbol[7:4] : 4'b0;
    wire [3:0] async_val=async_symbol[3:0];
    assign sampled_pins = async_host ? uo : {oe[3:0],pins};
    always @(posedge clk)
        if (reset_fixture) async_host<=0;
        else if(strobe && opcode==10 && request[27:24]==2) async_host<=request[0];
    always @(posedge clk)
        if(reset_fixture) async_enable<=0;
        else if(strobe && opcode==10 && request[27:24]==0) async_enable<=request[3:0]==4;
    // The script may add a third-party stretch/glitch while a target is active.
    assign peer_drive = script_drive | target_drive | async_drive | {3'b0,onewire_pull} | raw_mask;
    wire [3:0] peer_low=(script_drive & ~script_value) | (target_drive & ~target_value) |
                        (async_drive & ~async_val) | {3'b0,onewire_pull} | (raw_mask & ~raw_value);
    wire [3:0] peer_high=(script_drive & script_value) | (target_drive & target_value) |
                         (async_drive & async_val) | (raw_mask & raw_value);
    assign peer_value=peer_high & ~peer_low;
    wire [31:0] target0, target1, target2;
    peripheral partner(.clk(clk),.reset(reset_fixture),
        .config_write(strobe && opcode==10 && request[27:24]==0),
        .option_write(strobe && opcode==10 && request[27:24]==1),
        .config_data(request[23:0]),.pins(pins),.drive(target_drive),.value(target_value),
        .detail0(target0),.detail1(target1),.detail2(target2));
    reg [3:0] idle_drive = 0, idle_value = 0, pulls = 4'hf;
    // Only the script can coexist with a selected target. Compare separate
    // drivers directly so transitions within one source do not self-collide.
    wire [3:0] peer_clash=(script_drive & target_drive & (script_value ^ target_value)) |
                          (script_drive & async_drive & (script_value ^ async_val)) |
                          (script_drive & raw_mask & (script_value ^ raw_value)) |
                          (script_drive & script_value & {3'b0,onewire_pull});
    wire collision = |((oe[3:0] & out[3:0] & peer_low) |
                        (oe[3:0] & ~out[3:0] & peer_high) | peer_clash);
    // Wired-low resolution, direction strobes recorded for the decoder.
    assign pins = (~oe[3:0] | out[3:0]) & (~peer_low) &
                  (oe[3:0] | peer_drive | pulls);

    wire cs_n, sclk, mosi, busy, finished;
    reg start_frame = 0;
    reg [4:0] frame_bits = 24;
    reg [3:0] half_period = 8;
    reg [1:0] status_mux = 0;
    reg [7:0] fifo_status, fifo_head;
    reg [7:0] status = 0, result = 0;

    reg [2:0] disturbance = 0;
    reg [17:0] disturb_delay = 0, disturb_timer = 0;
    reg disturb_pending = 0;
    wire disturb_now = disturb_pending && disturb_timer == 0;
    wire abort_launch = disturb_now && disturbance == 3;
    wire fire = (finished && start_frame) || (strobe && opcode==12);
    wire launch = strobe && opcode == 2;
    serial_master host(.clk(clk), .reset(reset_fixture), .launch(launch || abort_launch),
        .frame(abort_launch ? 24'h060000 : request[23:0]), .frame_bits(frame_bits), .half_period(half_period),
        .cs_n(cs_n), .sclk(sclk), .mosi(mosi), .busy(busy), .finished(finished));

    always @(posedge clk) begin
        status_mux <= status_mux + 1'b1;
        case(status_mux)
            0: result <= uo;
            1: status <= uo;
            2: fifo_status <= uo;
            3: fifo_head <= uo;
        endcase
        if (reset_fixture) begin
            reset_count <= 16;
            ena <= 1;
            start_frame <= 0;
            frame_bits <= 24;
            half_period <= 8;
            idle_drive <= 0;
            idle_value <= 0;
            pulls <= 4'hf;
            disturb_pending <= 0;
            disturbance <= 0;
        end else begin
            if (reset_count != 0) reset_count <= reset_count - 1'b1;
            if (launch) start_frame <= request[23:16] == 8'h05;
            if (abort_launch || finished) start_frame <= 0;
            if (strobe && opcode == 4) begin
                idle_drive <= request[11:8];
                idle_value <= request[7:4];
                pulls <= request[3:0];
            end
            if (strobe && opcode == 5) begin
                frame_bits <= request[4:0];
                half_period <= request[11:8]==0 ? 8 : request[11:8];
            end
            if (strobe && opcode == 6) begin
                disturbance <= request[22:20];
                disturb_delay <= request[17:0];
            end
            if (fire && disturbance != 0) begin
                disturb_timer <= disturb_delay;
                disturb_pending <= 1;
            end else if (disturb_pending) begin
                if (disturb_now) begin
                    disturb_pending <= 0;
                    if (disturbance == 1) reset_count <= 16;
                    if (disturbance == 2) ena <= 0;
                end else disturb_timer <= disturb_timer - 1'b1;
            end
            if (strobe && opcode == 7) ena <= request[0];
        end
    end

    tt_um_haibara_ppe1 dut(.clk(clk), .rst_n(reset_count == 0), .ena(ena),
        .ui_in({3'h0,async_host ? external_host : {status_mux,mosi,sclk,cs_n}}), .uo_out(uo),
        .uio_in({4'hf,pins}), .uio_out(out), .uio_oe(oe));

    wire clear_script = strobe && opcode == 4;
    wire peer_active, peer_failed;
    wire [7:0] peer_pc, peer_length;
    peer external_device(.clk(clk), .reset(reset_fixture), .clear(clear_script),
        .append(strobe && opcode == 3), .fire(fire), .instruction(request[23:0]),
        .pins(pins), .device_oe(oe[3:0]),
        .idle_drive(clear_script ? request[11:8] : idle_drive),
        .idle_value(clear_script ? request[7:4] : idle_value),
        .drive(script_drive), .value(script_value), .active(peer_active),
        .failed(peer_failed), .pc_out(peer_pc), .length(peer_length));

    reg [23:0] cycles;
    reg [9:0] trace_count = 0;
    reg recording = 0, first_row = 0, collided = 0, overflow = 0;
    reg upper_oe = 0;
    // Register the sampled bus once before both change detection and trace
    // storage. A USER2 transition near clk must not make these two paths
    // independently disagree about whether a sample changed.
    reg [23:0] observed;
    always @(posedge clk)
        observed <= {1'b0, status[2:0], out[3:0], peer_drive, peer_value, pins, oe[3:0]};
    reg [23:0] previous;
    (* ram_style = "block" *) reg [47:0] trace [0:511];
    reg [47:0] trace_latch;
    reg [1:0] read_phase = 0;
    reg read_high;
    always @(posedge clk) begin
        if (fire) begin
            cycles <= 0;
            recording <= 1;
            first_row <= 1;
            trace_count <= 0;
            collided <= 0;
            upper_oe <= 0;
            overflow <= 0;
        end else if (recording) begin
            collided <= collided || collision;
            upper_oe <= upper_oe || |oe[7:4];
            if (strobe && opcode == 4'hb) recording <= 0;
            if (cycles == 24'hffffff) begin
                overflow <= 1;
                recording <= 0;
            end else cycles <= cycles + 1'b1;
            if (first_row || previous != observed) begin
                first_row <= 0;
                previous <= observed;
                if (trace_count < 512) begin
                    trace[trace_count[8:0]] <= {cycles,observed};
                    trace_count <= trace_count + 1'b1;
                end else begin
                    overflow <= 1;
                    recording <= 0;
                end
            end
        end
        if (reset_fixture) begin
            recording <= 0;
            trace_count <= 0;
            collided <= 0;
            overflow <= 0;
            upper_oe <= 0;
        end

        if (strobe && opcode == 8) begin
            case (request[3:0])
                0: response <= 32'h50504532; // PPE2 fixture
                1: response <= {16'hc5a1,status,result};
                2: response <= {13'b0,upper_oe,peer_failed,overflow,collided,
                                peer_active,recording,busy,2'b00,trace_count};
                3: response <= {8'b0,peer_length,peer_pc,4'b0,pins};
                4: response <= target0;
                5: response <= target1;
                6: response <= target2;
                7: response <= {16'hf1f0,fifo_status,fifo_head};
                8: response <= survey_clocks;
                9: response <= survey_scl_low;
                10: response <= survey_sda_low;
                11: response <= {survey_scl_edges,survey_sda_edges};
                12: response <= onewire_state;
                default: response <= 32'hffffffff;
            endcase
        end
        if (strobe && opcode == 9) begin
            trace_latch <= trace[request[8:0]];
            read_high <= request[9];
            read_phase <= 1;
        end else if (read_phase != 0) begin
            response <= read_high ? {8'b0,trace_latch[23:0]} : {8'b0,trace_latch[47:24]};
            read_phase <= 0;
        end
    end
endmodule
`default_nettype wire
