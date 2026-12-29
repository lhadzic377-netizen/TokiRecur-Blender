#!/usr/bin/env bash
# Fail before a render if the approved project/disk limits would be exceeded.
set -euo pipefail
ROOT=/home/lukehadzic/starship-catch
FREE_KB=$(df -Pk /home/lukehadzic | awk 'NR==2 {print $4}')
PROJECT_KB=$(du -sk "$ROOT" | awk '{print $1}')
printf 'free_KiB=%s project_KiB=%s\n' "$FREE_KB" "$PROJECT_KB"
if (( FREE_KB * 1024 < 15*1024*1024*1024 + 100000000 )); then
    echo 'Stop: free disk is below the approved 15 GB floor.' >&2
    exit 2
fi
if (( PROJECT_KB * 1024 > 34900000000 )); then
    echo 'Stop: project exceeds the approved 35 GB cap.' >&2
    exit 3
fi
