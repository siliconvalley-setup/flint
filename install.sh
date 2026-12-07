#!/bin/sh
# flint installer wrapper — finds a Python 3.7+ and runs install.py.
set -u
DIR="$(cd "$(dirname "$0")" && pwd)"
FOUND=
for name in python3 python; do
    PY="$(command -v "$name" 2>/dev/null)" || continue
    FOUND=1
    # install.py does not parse in Python 2 and imports pathlib (3.4+) first:
    # gate here so an old interpreter gets the message, not a traceback.
    if "$PY" -c 'import sys; sys.exit(sys.version_info < (3, 7))'; then
        exec "$PY" "$DIR/install.py" "$@"
    fi
done
if [ -z "$FOUND" ]; then
    echo 'flint install: python3 not found on PATH' >&2
    exit 1
fi
echo 'flint install: needs Python 3.7+' >&2
exit 1
