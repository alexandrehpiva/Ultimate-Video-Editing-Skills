#!/usr/bin/env bash
# Re-download the tracks listed in CATALOG.md that are missing from this folder.
# Source: https://assets.mixkit.co/music/<ID>/<ID>.mp3  (Mixkit Stock Music Free License; do not redistribute the audio alone)
set -euo pipefail
cd "$(dirname "$0")"
for id in $(grep -oE '^\| *[0-9]+ *\| *[^|]+\| *[^|]+\| *[0-9]+' CATALOG.md | awk -F'|' '{gsub(/ /,"",$5); print $5}'); do
  if [ -s "$id.mp3" ]; then echo "ok      $id.mp3"; continue; fi
  echo "fetch   $id.mp3"
  curl -fL --retry 2 -o "$id.mp3.part" "https://assets.mixkit.co/music/$id/$id.mp3" && mv "$id.mp3.part" "$id.mp3"
done
