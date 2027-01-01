#!/bin/sh
# Build the itabler2.dll proxy (32-bit x86 DLL, MinGW-w64).
# Override the compiler with:  GCC=/path/to/i686-w64-mingw32-gcc sh hook/build.sh
set -e
cd "$(dirname "$0")"
if [ -z "$GCC" ]; then
  if [ -x /d/Games/_dev/common/toolchain/mingw-i686/mingw32/bin/gcc.exe ]; then
    GCC=/d/Games/_dev/common/toolchain/mingw-i686/mingw32/bin/gcc.exe
  elif command -v i686-w64-mingw32-gcc >/dev/null 2>&1; then
    GCC=i686-w64-mingw32-gcc
  else
    GCC=gcc
  fi
fi
"$GCC" -O2 -shared -o itabler2.dll proxy.c detour.S proxy.def
echo "built itabler2.dll: $(md5sum itabler2.dll | cut -d' ' -f1)"
