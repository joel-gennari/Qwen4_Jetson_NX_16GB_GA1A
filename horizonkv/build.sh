#!/bin/bash
# Rebuild llama only. Copy the pinned stock SM87 GGML backends unchanged.
set -euo pipefail
root=$HOME/qwen4
cmake=$root/tools/cmake/data/bin/cmake
ninja=$(sed -n 's/^CMAKE_MAKE_PROGRAM:FILEPATH=//p' "$root/llama.cpp/build/CMakeCache.txt")
[[ "$ninja" == /* && -x "$ninja" && "${ninja##*/}" == ninja ]]
mkdir -p build/bin
cp -a "$root"/llama.cpp/build/bin/libggml*.so* build/bin/
(cd build/bin && sha256sum -c - <<'HASH'
2e3d2cb65cc593eeb40b29b13db90474552a1e9fe1187b5171504ff8864c0600  libggml-base.so.1
c7f9ed48860a8d3349ee7e8f2c6085d97a7a42a9bed92697753cc1851a08fc32  libggml-cpu.so.1
08f97efef5e654376381ba7e0a3bb911a6bde7f4d69a8b77ae7f980fb5136295  libggml-cuda.so.1
3ae7457a55aa6747a6f2770670271d2cd7321a1cc0f6918524abf515a38d3d16  libggml.so.1
HASH
)
"$cmake" -G Ninja -S src -B build -DCMAKE_MAKE_PROGRAM="$ninja" -DCMAKE_BUILD_TYPE=Release \
    -DGGML_CUDA=ON -DCMAKE_CUDA_ARCHITECTURES=87 -DLLAMA_BUILD_TESTS=OFF \
    -DLLAMA_BUILD_TOOLS=OFF -DLLAMA_BUILD_EXAMPLES=OFF -DLLAMA_BUILD_SERVER=OFF
mapfile -t objects < <("$ninja" -C build -t targets all | sed -n 's/^\(src\/CMakeFiles\/llama.dir\/.*\.o\): .*/\1/p')
test "${#objects[@]}" -gt 20
"$ninja" -C build -j4 "${objects[@]}"
(cd build && g++ -shared -Wl,-soname,libllama.so.1 -Wl,--no-undefined -o bin/libllama.so.1 \
    "${objects[@]}" -Lbin -lggml -lggml-base -lggml-cpu -lggml-cuda -pthread && ln -sf libllama.so.1 bin/libllama.so)
sha256sum build/bin/libllama.so.1
