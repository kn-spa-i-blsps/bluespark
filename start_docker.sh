#!/usr/bin/env bash
# =============================================================================
# start_docker.sh: update the Docker image and start BlueSpark on this Pi
#
# The image is NOT built on the Pi. GitHub builds it (.github/workflows/
# docker-image.yml) and publishes it as ghcr.io/kn-spa-i-blsps/bluespark.
# This script:
#
#   1. checks that this Pi knows its role (WHICH_RPI in .env) and that the
#      bench stack is not running. If this Pi is the governer and it is
#      already running, it stops here: updating would kill a running mission
#   2. downloads the newest image; without internet it keeps the image this
#      Pi already has, so the robot still starts (e.g. at the pool)
#   3. starts the container in the background; if the image changed, Docker
#      replaces the running container with one from the new image
#   4. deletes old, unused BlueSpark images so they do not fill up the SD card
#   5. shows the logs, when run from a terminal. Ctrl+C closes only the log
#      view, the robot keeps running.
#
# Usage, on the Pi (works from any folder):
#   ./start_docker.sh
#
# At boot, deploy/bluespark.service runs this script, so a Pi with internet
# updates itself. Your code is not in the image (it is mounted from this
# folder), so code changes still only need `git pull` and a restart.
# =============================================================================
set -euo pipefail

# Work in the repo folder (where this script is), wherever it was started from:
# docker compose looks for its files and for .env in the current folder.
cd "$(dirname "$(realpath "$0")")"

COMPOSE=(docker compose -f docker-compose.prod.yml)
PULL_TIMEOUT=900 # s; a first download over slow Wi-Fi can take minutes

# --- 1. Checks ---------------------------------------------------------------
ROLE="$(sed -n 's/^WHICH_RPI=//p' .env 2>/dev/null || true)"
if [ -z "$ROLE" ]; then
    echo "This Pi does not know its role: no WHICH_RPI in .env."
    echo "Set it, e.g.:  echo \"WHICH_RPI=front\" > .env   (front | down | side | governer)"
    exit 1
fi
echo "Role of this Pi: $ROLE"

# The bench stack drives the same Pixhawk and thrusters as prod: never both at once.
if [ "$(docker inspect -f '{{.State.Running}}' bluespark_bench 2>/dev/null)" = "true" ]; then
    echo "The bench stack (bluespark_bench) is running. Stop it first:"
    echo "  docker compose -f docker-compose.bench.yml down"
    exit 1
fi

# A running governer may be in the middle of a mission: updating would replace
# its container and kill the mission. This also happens after a power cut:
# Docker restarts the container by itself (restart: unless-stopped) before the
# boot service runs this script. So leave a running governer alone.
if [ "$ROLE" = "governer" ] &&
    [ "$(docker inspect -f '{{.State.Running}}' bluespark_governer 2>/dev/null)" = "true" ]; then
    echo "bluespark_governer is already running (maybe mid-mission): not updating it."
    echo "To update, stop it first when it is safe:"
    echo "  docker compose -f docker-compose.prod.yml down && ./start_docker.sh"
    if [ -t 1 ]; then
        echo "Showing logs: Ctrl+C closes this view, the robot keeps running."
        "${COMPOSE[@]}" logs -f
    fi
    exit 0
fi

# --- 2. Download the newest image ---------------------------------------------
# If the image did not change, Docker notices and downloads nothing.
IMAGE="$("${COMPOSE[@]}" config --images)"
image_id() { docker image inspect -f '{{.Id}}' "$IMAGE" 2>/dev/null || true; }
OLD_ID="$(image_id)"

echo "Checking for a newer image ($IMAGE)..."
# The output is shown live and also kept, to tell apart why a download failed.
PULL_LOG="$(mktemp)"
trap 'rm -f "$PULL_LOG"' EXIT
PULL_RC=0
timeout "$PULL_TIMEOUT" "${COMPOSE[@]}" pull 2>&1 | tee "$PULL_LOG" || PULL_RC=${PIPESTATUS[0]}

if [ "$PULL_RC" -eq 0 ]; then
    if [ "$(image_id)" = "$OLD_ID" ]; then
        echo "Image is already up to date."
    else
        echo "Downloaded a new image."
    fi
else
    if [ "$PULL_RC" -eq 124 ]; then
        echo "Could not download the image: gave up after $((PULL_TIMEOUT / 60)) min (slow or no internet)."
    elif grep -qiE 'manifest unknown|not found' "$PULL_LOG"; then
        echo "Could not download the image: there is no image $IMAGE."
        echo "Check IMAGE_TAG in .env; the available tags are listed under Packages on GitHub."
    elif grep -qiE 'denied|unauthorized|forbidden' "$PULL_LOG"; then
        echo "Could not download the image: access denied. Is the package still public on GitHub?"
    elif grep -qiE 'no such host|dial tcp|network is unreachable|i/o timeout|connection refused|tls handshake' "$PULL_LOG"; then
        echo "Could not download the image: no internet."
    else
        echo "Could not download the image (see the error above)."
    fi
    echo "Starting with the image this Pi already has."
fi

# --- 3. Start ------------------------------------------------------------------
if ! "${COMPOSE[@]}" up -d; then
    echo "Could not start the container. If this Pi has no image yet and no"
    echo "internet, copy the image from a laptop (RASPBERRY_PI.md: \"No internet\")."
    exit 1
fi

# --- 4. Clean up ----------------------------------------------------------------
# After an update the previous image is no longer used; each is several GB.
# Only old BlueSpark images from GitHub (they carry this label), never other
# images on the Pi. A failed clean-up must not fail the start: the robot runs.
docker image prune -f \
    --filter "label=org.opencontainers.image.source=https://github.com/kn-spa-i-blsps/bluespark" \
    >/dev/null || echo "Could not delete old images (not a problem, the robot runs)."

# --- 5. Logs (only when someone is watching) ------------------------------------
if [ -t 1 ]; then
    echo "Started. Showing logs: Ctrl+C closes this view, the robot keeps running."
    "${COMPOSE[@]}" logs -f
else
    echo "Started."
fi
