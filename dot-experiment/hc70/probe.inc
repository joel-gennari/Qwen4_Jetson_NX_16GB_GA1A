    constexpr int modes = 7;
    cudaStream_t stream;
    CHECK(cudaStreamCreateWithFlags(&stream, cudaStreamNonBlocking));
    for (int n : {4,5}) {
        auto launch=[&](int mode,int t,int stride) {
            const char *xt=x+t*xbytes;
            const int4 *yt=y+t*ysize;
            switch(mode) {
                case 0:
                    mul_mat_q_few<GGML_TYPE_Q8_0,1,1,false,false><<<grid,threads,original,stream>>>
                       (xt,yt,nullptr,nullptr,a,units,rows,n,8704,stride,1,0,0,1,0,0,true,nullptr);
                    break;
// MODES
                default: exit(4);
            }
        };
        for (int stride : {rows,padded}) for (int t=0;t<tensors;++t) {
            for (int mode=0;mode<modes;++mode) {
                auto out = mode ? b : a;
                CHECK(cudaMemsetAsync(out,0xff,bytes,stream));
                launch(mode,t,stride); CHECK(cudaGetLastError());
                CHECK(cudaStreamSynchronize(stream));
                CHECK(cudaMemcpy(host[mode!=0].data(),out,bytes,cudaMemcpyDeviceToHost));
                if (!mode) continue;
                for (int i=0;i<span;++i) {
                    const uint32_t guard=0xffffffffu;
                    const bool valid=i/stride<n && i%stride<rows;
                    if ((valid ? !std::isfinite(host[0][i]) : std::memcmp(&host[0][i],&guard,4)!=0)
                        || std::memcmp(&host[0][i],&host[1][i],4)) {
                        printf("Mismatch %d %d %d %d\n",n,t,i,mode);
                        return 3;
                    }
                }
            }
        }
        printf("parity %d %d %d\n",seed,n,2*tensors*n*rows*(modes-1));
        cudaGraphExec_t exec[modes];
        for (int m=0;m<modes;++m) {
            cudaGraph_t graph;
            CHECK(cudaStreamBeginCapture(stream,cudaStreamCaptureModeGlobal));
            for (int t=0;t<tensors;++t) launch(m,t,rows);
            CHECK(cudaStreamEndCapture(stream,&graph));
            CHECK(cudaGraphInstantiate(&exec[m],graph,nullptr,nullptr,0));
            CHECK(cudaGraphDestroy(graph));
        }
        for (int r=-14;r<28;++r) {
            float ms[modes];
            for (int j=0;j<modes;++j) {
                const int m=(r+14+(seed==70103 ? j : modes-j))%modes;
                CHECK(cudaEventRecord(start,stream));
                CHECK(cudaGraphLaunch(exec[m],stream));
                CHECK(cudaEventRecord(stop,stream)); CHECK(cudaEventSynchronize(stop));
                CHECK(cudaEventElapsedTime(&ms[m],start,stop));
            }
            if (r>=0) {
                printf("timing %d %d %d",seed,n,r);
                for (float v : ms) printf(" %.3f",v*1000/tensors);
                puts("");
            }
        }
        for (auto graph_exec : exec) CHECK(cudaGraphExecDestroy(graph_exec));
    }
    CHECK(cudaStreamDestroy(stream));
    CHECK(cudaEventDestroy(start)); CHECK(cudaEventDestroy(stop));
    CHECK(cudaFree(a)); CHECK(cudaFree(b)); CHECK(cudaFree(x)); CHECK(cudaFree(y));
    return 0;
}

int main() {
    for (int seed : {70103,70419}) {
        int rc = test(seed);
        if (rc) return rc;
    }
    puts("complete");
    return 0;
}
