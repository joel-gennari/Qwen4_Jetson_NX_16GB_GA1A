#include "observe.cuh"
#define OK(call) do { if ((call) != cudaSuccess) return __LINE__; } while (0)
int main() {
    cudaStream_t stream;
    cudaGraph_t graph;
    cudaGraphExec_t exec;
    int32_t * ids = nullptr;
    int32_t fixture[45] = {};
    OK(cudaStreamCreateWithFlags(&stream, cudaStreamNonBlocking));
    OK(cudaMalloc(&ids, sizeof(fixture)));
    OK(cudaStreamBeginCapture(stream, cudaStreamCaptureModeRelaxed));
    OK(reuse13_enqueue(ids, 9, 2, stream));
    OK(cudaStreamEndCapture(stream, &graph));
    OK(cudaGraphInstantiate(&exec, graph, nullptr, nullptr, 0));
    for (int pass = 0; pass < 4; ++pass) {
        for (int t = 0; t < 5; ++t) {
            for (int r = 0; r < 8; ++r) {
                fixture[9*t+r] = pass == 0 ? 8*t+r : (pass == 1 ? r : 4*t+r);
            }
            fixture[9*t+8] = -1; // padding
        }
        if (pass == 3) fixture[2] = -1;
        OK(cudaMemcpy(ids, fixture, sizeof(fixture), cudaMemcpyHostToDevice));
        OK(cudaGraphLaunch(exec, stream));
        OK(cudaStreamSynchronize(stream));
    }
    OK(cudaGraphExecDestroy(exec));
    OK(cudaGraphDestroy(graph));
    OK(cudaStreamDestroy(stream));
    OK(cudaFree(ids));
    return 0;
}
