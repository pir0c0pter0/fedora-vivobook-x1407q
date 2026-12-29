#!/bin/bash
# Run from an empty work directory. Does not install or select any boot entry.
set -euo pipefail
kit=$(dirname "$(readlink -f "$0")")
archive=$(realpath "${1:?Expected the path to linux-7.4.tar.xz}")
mode=${2:-full}
case "$mode" in
    prepare|partial|full) ;;
    *) echo 'Expected prepare, partial or full' >&2; exit 2 ;;
esac
if [[ "$mode" != prepare ]]; then
    : "${YOGA_TOOLCHAIN:?Select a local ARM64 Podman toolchain image}"
fi
echo "$(cut -d' ' -f1 "$kit/linux-7.4.sha256")  $archive" |sha256sum -c -
mkdir src out
tar -xJf "$archive" -C src
mv src/linux-7.4 src/linux
grep -Eq '^EXTRAVERSION =[[:blank:]]*$' src/linux/Makefile
while read -r patch; do
    (cd src/linux && GIT_CEILING_DIRECTORIES="$(dirname "$PWD")" git apply --whitespace=error "$kit/$patch")
done < "$kit/series"
"$kit/modules.sh" src
cp "$kit/yoga.config" out/.config
cp "$kit/make-kernel" src/
[[ "$mode" != prepare ]] || exit 0
taskset -c 0-2 podman run --rm --network=none --pull=never --security-opt=no-new-privileges \
    -e KBUILD_BUILD_HOST="${KBUILD_BUILD_HOST:-yoga-r5}" -e KBUILD_BUILD_USER=root \
    -v "$PWD/src:/src:Z" -v "$PWD/out:/out:Z" -w /src/linux "$YOGA_TOOLCHAIN" \
    taskset -c 0-2 bash /src/make-kernel "$mode"
if [[ "$mode" == full ]]; then
    kv=$(cat out/include/config/kernel.release)
    depmod -b "$PWD/out/stage" -ae -F "$PWD/out/System.map" "$kv"
    sha256sum out/arch/arm64/boot/Image
    (cd "out/stage/lib/modules/$kv" && find kernel updates -name '*.ko' -print0 |
        LC_ALL=C sort -z | xargs -0 sha256sum) >out/modules.sha256
fi
