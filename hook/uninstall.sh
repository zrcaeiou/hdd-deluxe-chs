#!/bin/sh
# Thin wrapper around tools/deploy.py --restore.
exec python -I -X utf8 "$(dirname "$0")/../tools/deploy.py" --restore "$@"
