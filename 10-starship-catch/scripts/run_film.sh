#!/bin/bash
set -euo pipefail
root=/home/lukehadzic/starship-catch
cd "$root"
if [[ -f "$root/cache/approved-v2.ready" ]]; then
    mv "$root/cache/approved-v2.ready" "$root/cache/approved-v2.started"
fi
exec 9>"$root/cache/film.lock"
flock -n 9 || { echo "This film is already rendering"; exit 1; }
export SCENE="$root/review.blend"
unset FINAL_START FINAL_END ENCODER_TEST
stage() {
    printf '%s %s\n' "$(date -Is)" "$1" | tee "$root/cache/film-status.txt"
}
trap 'stage "Failed at line $LINENO. See cache/film.log"' ERR
printf '%s  %s\n' ede3ba4e51774576030f44c6cb8cbd4f8357bf6609342316d3bf47de1ee36dac "$SCENE" | sha256sum -c -
stage 'Verifying checkpoint'
bash "$root/scripts/disk_guard.sh"
python3 "$root/scripts/verify_movie.py" "$root/preview/starship-catch-preview.mp4"
python3 - <<'PY'
from pathlib import Path
import json
root = Path('/home/lukehadzic/starship-catch')
cache = root/'cache'
stills = json.loads((cache/'checkpoint-stills.json').read_text())
assert {(s['shot'],s['frame']) for s in stills}=={('A',93),('B',153),('C',313),('D',468)}
assert json.loads((cache/'preview-validation.json').read_text())['passed']
assert json.loads((cache/'validation.json').read_text())['passed']
assert json.loads((cache/'clearance.json').read_text())['summary']['overlaps']==0
for sub,pattern in [('data','fluid_data_%04d.vdb'),('noise','fluid_noise_%04d.vdb'),('config','config_%04d.uni')]:
    assert all((cache/'fluid-catch-v2'/sub/(pattern % n)).stat().st_size>0 for n in range(1,481))
PY
stage 'Rendering 4K EXRs'
bash "$root/scripts/blender.sh" render_final.py
stage 'Encoding and decoding both masters'
bash "$root/scripts/encode_final.sh"
stage 'Checking frame-to-frame differences'
python3 "$root/scripts/verify_movie.py" "$root/renders/starship-catch-4k-master.mov"
python3 "$root/scripts/verify_movie.py" "$root/renders/starship-catch-4k.mp4"
stage 'Both masters passed automated checks. Ready for visual review.'
