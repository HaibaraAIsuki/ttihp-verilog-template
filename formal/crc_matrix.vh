wire [15:0] reference_crc = {
    ^(crc_input & 32'h0c880c88),
    ^(crc_input & 32'h06440644),
    ^(crc_input & 32'h03220322),
    ^(crc_input & 32'h81918191),
    ^(crc_input & 32'hcc40cc40),
    ^(crc_input & 32'h66206620),
    ^(crc_input & 32'hb310b310),
    ^(crc_input & 32'hd988d988),
    ^(crc_input & 32'hecc4ecc4),
    ^(crc_input & 32'h76627662),
    ^(crc_input & 32'h3b313b31),
    ^(crc_input & 32'h91109110),
    ^(crc_input & 32'hc888c888),
    ^(crc_input & 32'h64446444),
    ^(crc_input & 32'h32223222),
    ^(crc_input & 32'h19111911)
};
