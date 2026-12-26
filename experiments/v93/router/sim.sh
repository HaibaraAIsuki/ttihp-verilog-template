#!/bin/bash
# SPDX-License-Identifier: Apache-2.0
set -eu
root=$(cd "$(dirname "$0")" && pwd)
mkdir "$3"
sed 's/module ppe_router /module baseline /' "$1" > "$3/base.v"
for full in 0 1; do
    iverilog -g2012 -s router_tb -Prouter_tb.FULL=$full -o "$3/check$full" "$3/base.v" "$2" "$root/router_tb.sv"
    vvp "$3/check$full"
done
