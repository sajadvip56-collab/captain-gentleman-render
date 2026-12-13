#!/bin/bash
# Recreate the /workspace layout the long-form scripts expect (see docs/RENDER_GUIDE.md), pointing into this checkout.
# Usage: bash ci/lf_layout.sh [repo_root]     (needs write access to /workspace; in GitHub Actions it uses sudo once)
set -euo pipefail
REPO=$(cd "${1:-$(dirname "$0")/..}" && pwd)
if [ ! -w /workspace ] 2>/dev/null; then sudo mkdir -p /workspace && sudo chown "$(id -u):$(id -g)" /workspace; fi
mkdir -p /workspace
ln -sfn "$REPO"               /workspace/captain-gentleman-yt-publisher
ln -sfn "$REPO/remotion-zi1"  /workspace/captain-gentleman-remotion
ln -sfn "$REPO/longform"      /workspace/captain-gentleman-longform
mkdir -p /workspace/captain-gentleman-final/qa /workspace/captain-gentleman-local-videos/videos_front
cp "$REPO/final-metadata/outfit_rotation.json" "$REPO/final-metadata/scripts_all_10.json" "$REPO/final-metadata/queue.json" /workspace/captain-gentleman-final/
echo "layout ready -> $REPO"
