#!/usr/bin/env bash
# Build the backend's Lambda image (`Dockerfile.lambda`).
#
# The two agents come from their own private repositories, at a release
# tag or a pushed commit: each one is exported with `git archive` from a
# local checkout and handed to the build as a named context, so the
# image holds exactly that version and no git history or credentials.
#
# Usage:
#   GALANTO_REPO=<agent-galanto checkout> \
#   NICKS_TAGGER_REPO=<agent-nicks_tagger checkout> \
#       scripts/build_lambda_image.sh <galanto ref> <nicks_tagger ref> [image]
#
# The image defaults to `agents7-ui-backend:latest`. Lambda wants a
# single-platform image with no attestation manifests, hence the three
# flags on `docker build`.
set -euo pipefail

if [[ $# -lt 2 ]]; then
    sed -n '2,16p' "$0"
    exit 2
fi
galanto_tag=$1
nicks_tag=$2
image=${3:-agents7-ui-backend:latest}
: "${GALANTO_REPO:?set GALANTO_REPO to the agent-galanto checkout}"
: "${NICKS_TAGGER_REPO:?set NICKS_TAGGER_REPO to the agent-nicks_tagger checkout}"

root=$(dirname "$(dirname "$(realpath "$0")")")
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

mkdir "$work/galanto" "$work/nicks_tagger"
git -C "$GALANTO_REPO" archive "$galanto_tag" | tar -x -C "$work/galanto"
git -C "$NICKS_TAGGER_REPO" archive "$nicks_tag" | tar -x -C "$work/nicks_tagger"

docker build \
    --platform linux/amd64 --provenance=false --sbom=false \
    --build-context "galanto=$work/galanto" \
    --build-context "nicks_tagger=$work/nicks_tagger" \
    -f "$root/Dockerfile.lambda" -t "$image" "$root"
