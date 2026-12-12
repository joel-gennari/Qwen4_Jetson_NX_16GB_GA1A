set -e
g++ -O3 -std=c++17 -I llama.cpp/common -I llama.cpp/include -I llama.cpp/ggml/include -I llama.cpp/vendor tune/compact_test.cpp -o tune-04/check
./tune-04/check
python tune/build.py sampler compact
