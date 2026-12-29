#!/bin/bash
# Use only the 7.4 sources, board-specific additions and the adaptation patch.
set -euo pipefail
kit=$(dirname "$(readlink -f "$0")")
src=$(realpath "$1")
mkdir "$src/yoga"
cp -R "$kit"/custom/extmod "$src/yoga/"
cp "$kit/../camera/ir/vd55g0.c" "$src/yoga/extmod/extmod-vd55g0/"
while read -r from to; do
  cp "$src/linux/$from" "$src/yoga/$to"
done <"$kit/extmod.map"
cd "$src/yoga"
GIT_CEILING_DIRECTORIES="$src" git apply --whitespace=nowarn "$kit/extmod.patch"
sha256sum --quiet -c "$kit/extmod.sha256"
