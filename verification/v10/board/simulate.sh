#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
rtl=$(realpath "$1")
cd "$2"
iverilog -g2012 -DSIM -DSIM_TAPS -DPPE_PORTABLE_RAM -s tb -o board.vvp "$rtl"/*.v "$here/board.v" "$here/tb.sv"
vvp -N board.vvp "${@:3}"
