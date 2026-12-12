#!/bin/bash
set -eu
python -m pip install --target "$PWD/tools" --no-deps --only-binary :all: cmake==3.31.6
export PATH="$PWD/tools/cmake/data/bin:$PATH"
cmake --version
git clone --depth 1 https://github.com/ggml-org/llama.cpp
cd llama.cpp
git rev-parse HEAD
grep -n 'qwen4' src/llama-arch.cpp | head
cmake -S . -B build -G Ninja -DCMAKE_BUILD_TYPE=Release -DGGML_CUDA=ON -DCMAKE_CUDA_ARCHITECTURES=87 -DGGML_NATIVE=ON -DGGML_CUDA_GRAPHS=ON -DGGML_CUDA_FA_ALL_QUANTS=OFF -DLLAMA_OPENSSL=OFF -DLLAMA_CURL=OFF -DLLAMA_BUILD_TESTS=OFF -DLLAMA_BUILD_EXAMPLES=OFF
cmake --build build -j 4 --target llama-server
build/bin/llama-server --version
