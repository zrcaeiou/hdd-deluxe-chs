#!/bin/sh
# Thin wrapper around tools/deploy.py (copies data.dta, sounds_japan.dta and the itabler2.dll proxy).
exec python -I -X utf8 "$(dirname "$0")/../tools/deploy.py" "$@"
