#!/usr/bin/env bash
# T-20261210-16：hdl_gate 正式注入面（服务）。motion_interrupt_probe 的 --action 按空白分词，
# 不能直接塞 rosservice 的 YAML 引号，故用本包装。
set -u
SERVICE=${1:?service name}
VALUE=${2:?true|false}
timeout 5 rosservice call "$SERVICE" "data: $VALUE"
