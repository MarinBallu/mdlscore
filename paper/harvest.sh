#!/bin/sh
# Record calls made by a package's own tests.
# Usage: harvest.sh src/<package>-<version>, from a directory with calls/ and src/
set -e
name=$(basename "$1")
here=$(cd "$(dirname "$0")" && pwd)
out=$PWD/calls/$name.json
cd "$1"
root=$(pwd -P)
[ -d src ] && root=$root/src
CAP_ROOT=$root/ CAP_OUT=$out PYTHONPATH=$here:$root python -m pytest -q --maxfail=10000 \
    -p callcap -p no:cacheprovider -o addopts= -o filterwarnings= --continue-on-collection-errors
