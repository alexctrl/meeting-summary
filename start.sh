#!/usr/bin/env sh
# Meeting Summary - start the app. Closing the browser page stops it.
cd "$(dirname "$0")" || exit 1
exec python3 launch.py "$@"
