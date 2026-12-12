#!/usr/bin/env bash
# Builds NCEPLIBS-bufr and the satwnd decoder on Linux (used by CI).
set -euo pipefail

PIPE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
WORK="$PIPE_DIR/.build"
SRC="$WORK/NCEPLIBS-bufr"
BUILD="$WORK/build"
INSTALL="$WORK/install"

mkdir -p "$WORK" "$PIPE_DIR/bin" "$PIPE_DIR/share/bufr-tables"

# Pinned so CI builds the exact library version the decoders were verified against.
BUFR_SHA="a48a6fb669fb5652520b9e7d1a70cf64f4686ec3"
if [ ! -f "$SRC/CMakeLists.txt" ]; then
  git clone --depth 1 https://github.com/NOAA-EMC/NCEPLIBS-bufr.git "$SRC"
fi
git -C "$SRC" fetch --depth 1 origin "$BUFR_SHA"
git -C "$SRC" checkout -q "$BUFR_SHA"

sed -i 's/create_symlink/copy_if_different/' "$SRC/tables/CMakeLists.txt"

cmake -S "$SRC" -B "$BUILD" -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=OFF \
  -DCMAKE_INSTALL_PREFIX="$INSTALL"
cmake --build "$BUILD" -j "$(nproc)"

for name in TableB_STD_0_36 TableD_STD_0_36 CodeFlag_STD_0_36 \
            TableB_LOC_0_7_1 TableD_LOC_0_7_1 CodeFlag_LOC_0_7_1; do
  cp "$BUILD/tables/bufrtab.$name" "$PIPE_DIR/share/bufr-tables/"
done

gfortran -O2 -std=legacy -ffixed-line-length-none \
  -o "$PIPE_DIR/bin/dump_satwnd" "$PIPE_DIR/dump_satwnd.f" \
  -I"$BUILD/src" "$BUILD/src/libbufr_4.a"

gfortran -O2 -std=legacy -ffixed-line-length-none \
  -o "$PIPE_DIR/bin/dump_obs" "$PIPE_DIR/dump_obs.f" \
  -I"$BUILD/src" "$BUILD/src/libbufr_4.a"

echo "decoders: $PIPE_DIR/bin/dump_satwnd, $PIPE_DIR/bin/dump_obs"
