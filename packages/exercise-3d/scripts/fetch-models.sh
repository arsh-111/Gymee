#!/usr/bin/env bash
# Downloads the three Z-Anatomy FBX files the body is built from into models-source/
# (git-ignored: about 83 MB). Pinned to one commit so every build starts from the same files.
set -euo pipefail
COMMIT=6c7f9016bd5899ac8edafd31b9900c151df42ed6
BASE="https://raw.githubusercontent.com/LluisV/Z-Anatomy/${COMMIT}/Resources/Models/FBX"
DEST="$(dirname "$0")/../models-source"
mkdir -p "$DEST"
for name in "MuscularSystem100" "SkeletalSystem100" "Regions of human body100"; do
  target="$DEST/$name.fbx"
  if [ -s "$target" ]; then echo "have $name.fbx"; continue; fi
  curl -fL --proto "=https" --proto-redir "=https" --retry 3 -o "$target" "$BASE/${name// /%20}.fbx"
done
# The FBX files are binary; a Git LFS pointer (text) means the download went wrong.
for f in "$DEST"/*.fbx; do head -c 18 "$f" | grep -q "Kaydara FBX Binary" || { echo "not an FBX file: $f" >&2; exit 1; }; done
echo "models ready in $DEST"
