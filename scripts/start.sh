#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 HouHackathon-CHP
# SPDX-License-Identifier: Apache-2.0

opencity_select_ai_device() {
    local list='' index uuid
    local -a devices=() indices=()

    if command -v nvidia-smi >/dev/null 2>&1; then
        if ! list=$(nvidia-smi --query-gpu=index,uuid --format=csv,noheader,nounits 2>/dev/null); then
            list=''
        fi
    fi

    while IFS=, read -r index uuid; do
        index=${index//[[:space:]]/}
        uuid=${uuid//[[:space:]]/}
        if [[ $index =~ ^[0-9]+$ && $uuid =~ ^GPU-[[:xdigit:]-]+$ ]]; then
            devices[$((10#$index))]=$uuid
        fi
    done <<< "$list"
    indices=("${!devices[@]}")

    if (( ${#indices[@]} == 0 )); then
        export OPENCITY_AI_MODE=cpu-full OPENCITY_VLM_GPU_LAYERS=0
        unset OPENCITY_VLM_DEVICE OPENCITY_AI_GPU_DEVICE
        printf 'OpenCity AI: CPU\n' >&2
        return
    fi

    index=${indices[0]}
    if (( ${#indices[@]} >= 2 )); then
        index=${indices[1]}
    fi
    uuid=${devices[index]}
    export OPENCITY_AI_MODE=cuda OPENCITY_VLM_GPU_LAYERS=99
    export OPENCITY_VLM_DEVICE="$uuid" OPENCITY_AI_GPU_DEVICE="$uuid"
    printf 'OpenCity AI: GPU %s (%s)\n' "$index" "$uuid" >&2
}

if [[ ${BASH_SOURCE[0]} == "$0" ]]; then
    set -euo pipefail
    opencity_select_ai_device
    if [[ ${1:-} == --detect-only ]]; then
        exit 0
    fi
    cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
    exec docker compose up "$@"
fi
