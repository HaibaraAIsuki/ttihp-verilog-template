// SPDX-License-Identifier: Apache-2.0
// A single initial flush establishes the contract for arbitrary power-up state.
// Controls and payloads are unconstrained, including simultaneous requests.
module check_mailboxes(
    input wire clk, flush,
    input wire [3:0] invalidate, fault, publish, snapshot,
    input wire [63:0] publication,
    input wire [7:0] selector
);
    wire [63:0] words, inbox;
    wire [3:0] valid, inbox_valid, inbox_fresh;
    // The chip feeds the registered fault both to immediate visibility and
    // to the next rising-edge clear. Other invalidations are synchronous.
    wire [3:0] clear = invalidate | fault;
    ppe_mailboxes dut(
        .clk(clk), .flush(flush), .hide(fault), .clear(clear),
        .publish(publish), .snapshot(snapshot),
        .publication(publication), .selector(selector),
        .words(words), .valid(valid), .inbox(inbox),
        .inbox_valid(inbox_valid), .inbox_fresh(inbox_fresh)
    );
    reg seen=0;
    always @(posedge clk) begin
        seen<=1;
        if(!seen) assume(flush);
    end

    // Each writer has its own storage. A simultaneous read observes the
    // committed state, even on overwrite, clear or flush edges.
    for(genvar i=0; i<4; i=i+1) begin: slot
        wire [15:0] word=words[16*i+:16];
        wire [15:0] payload=publication[16*i+:16];
        always @(posedge clk) if(seen) begin
            if(fault[i] || $past(flush || clear[i])) begin
                assert(!valid[i]);
                assert(word==0);
            end else if($past(publish[i])) begin
                assert(valid[i]);
                assert(word==$past(payload));
            end else begin
                assert(valid[i]==$past(valid[i]));
                assert(word==$past(word));
            end
        end
    end

    // A reader remembers which publishers it has consumed since their last
    // writes. Switching selectors cannot consume a word on its own.
    for(genvar r=0; r<4; r=r+1) begin: reader
        wire [1:0] src=selector[2*r+:2];
        reg [3:0] consumed;
        always @(posedge clk) begin
            if(flush || clear[r]) consumed<=0;
            else consumed<=(consumed | (snapshot[r] ? (4'b1 << src) : 0))
                           & ~publish & ~clear;
            if(seen) begin
                assert(inbox[16*r+:16]==words[16*src+:16]);
                assert(inbox_valid[r]==valid[src]);
                assert(inbox_fresh[r]==(valid[src] && !consumed[src]));
            end
        end
    end

    always @(posedge clk) if(seen) begin
        // Simultaneous read of a committed word, followed by suppression.
        cover($past(valid[1] && words[31:16]==16'hac53 && snapshot[0] &&
                    selector[1:0]==1 && !clear[1] && !flush) &&
              fault[1] && !valid[1] && !inbox_valid[0] && !inbox_fresh[0] &&
              selector[1:0]==1 && snapshot[0] && inbox[15:0]==0);
        cover($past(&fault && !flush) && !fault && !valid && !inbox_fresh && !words);
        // Four distinct words, four simultaneous cross-reads.
        cover($past(&publish && !flush && !clear) && &valid &&
              words==64'h4455_3322_aa55_55aa && &snapshot &&
              selector==8'b00_11_10_01 && &inbox_fresh);
        // Readers 0 and 1 both select box 3. Only reader 0 consumed it.
        cover(selector[3:0]==4'hf && inbox_valid[1:0]==3 &&
              inbox_fresh[1:0]==2 && $past(snapshot[0] && selector[1:0]==3));
        // A new word and a snapshot coincide. The new word is still fresh.
        cover($past(snapshot[2] && selector[5:4]==0 && valid[0] &&
                    publish[0] && !flush && !clear) &&
              selector[5:4]==0 && inbox_fresh[2] && words[15:0]!=$past(words[15:0]));
        // Clear wins a collision on one lane without clearing the other three.
        cover($past(&valid && &publish && !flush && clear==4'b0010) && valid==4'b1101);
        cover($past(&valid && flush) && !valid && !inbox_fresh);
    end
endmodule
