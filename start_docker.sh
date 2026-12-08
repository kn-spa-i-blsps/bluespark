#!/usr/bin/env bash
# =============================================================================
# start_docker.sh: update the Docker image and start BlueSpark on this Pi
#
# The image is NOT built on the Pi. GitHub builds it (.github/workflows/
# docker-image.yml) and publishes it as ghcr.io/kn-spa-i-blsps/bluespark.
# This script:
#
#   1. checks that this Pi knows its role (WHICH_RPI in .env) and that the
#      bench stack is not running
#   2. downloads the newest image; without internet it keeps the image this
#      Pi already has, so the robot still starts (e.g. at the pool)
#   3. starts the container in the background; if the image changed, Docker
#      replaces the running container with one from the new image
#   4. deletes old, unused images so they do not fill up the SD card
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

# --- 2. Download the newest image ---------------------------------------------
# If the image did not change, Docker notices and downloads nothing.
echo "Checking for a newer image..."
if timeout "$PULL_TIMEOUT" "${COMPOSE[@]}" pull; then
    echo "Image is up to date."
else
    echo "Could not download the image (no internet?)."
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
docker image prune -f >/dev/null

# --- 5. Logs (only when someone is watching) ------------------------------------
if [ -t 1 ]; then
    echo "Started. Showing logs: Ctrl+C closes this view, the robot keeps running."
    "${COMPOSE[@]}" logs -f
else
    echo "Started."
fi
