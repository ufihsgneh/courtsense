#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
tmpdir=$(mktemp -d)
trap 'rm -rf "$tmpdir"' EXIT
rev=536b0662742c02347bc0e980a01041f333bce120
whisper_host=${HF_ENDPOINT:-https://huggingface.co}
while read -r digest target; do
  if [[ -f "$target" ]] && printf '%s  %s\n' "$digest" "$target" | sha256sum -c --status; then continue; fi
  mkdir -p "$(dirname "$target")"
  curl -fL --retry 3 "${whisper_host%/}/Systran/faster-whisper-small/resolve/$rev/${target##*/}" -o "$tmpdir/asset"
  printf '%s  %s\n' "$digest" "$tmpdir/asset" | sha256sum -c -
  mv "$tmpdir/asset" "$target"
done < config/whisper-small.sha256
curl -fL --retry 3 'https://registry.npmjs.org/@mediapipe/face_mesh/-/face_mesh-0.4.1633559619.tgz' -o "$tmpdir/mesh.tgz"
printf '%s  %s\n' 'f917e4448e25bc375a905d1d910f1bca450c5e23' "$tmpdir/mesh.tgz" | sha1sum -c -
mkdir -p frontend/public/vendor/mediapipe/face_mesh
tar xzf "$tmpdir/mesh.tgz" -C frontend/public/vendor/mediapipe/face_mesh --strip-components=1
python tools/install_gaze_assets.py
mkdir -p frontend/dist/vendor
cp -R frontend/public/vendor/. frontend/dist/vendor/
sha256sum -c config/whisper-small.sha256
