static_assert(QI8_0 == 8 && VDR_Q8_0_Q8_1_MMVQ == 2 && tokens == 5);
static_assert(calc_nwarps(GGML_TYPE_Q8_0,5,MMVQ_PARAMETERS_ORIN) == 2);
static_assert(calc_rows_per_block(GGML_TYPE_Q8_0,5,MMVQ_PARAMETERS_ORIN,false,2) == 2);

constexpr int rows106 = 8192, matrices106 = 16, guard106 = 16, modes106 = @MODES@;

static void trial106(int pass, int layout, int sx, int sy, int sd) {
    // Reinitialize the generator so each stride layout has identical live data.
    std::mt19937 rng(pass ? 106041 : 106017);
    const int nx = rows106*sx, ny = 5*sy, nd = 5*sd+2*guard106;
    std::vector<block_q8_0> vx(matrices106*nx);
    std::vector<block_q8_1> vy(matrices106*ny);
    std::memset(vx.data(),0xff,vx.size()*sizeof(block_q8_0));
    std::memset(vy.data(),0xff,vy.size()*sizeof(block_q8_1));
    for (int m = 0; m < matrices106; ++m) {
        for (int row = 0; row < rows106; ++row) {
            for (int k = 0; k < 8; ++k) {
                auto & w = vx[m*nx+row*sx+k];
                float d = 0.00025f*(1+rng()%32);
                if (rng() & 1) d = -d;
                // Include both zero signs on both reduction paths.
                w.d = __float2half(row < 4 ? (row < 2 ? -0.f : 0.f) : d);
                for (auto & q : w.qs) {
                    q = int(rng() & 255)-128;
                    if (row < 4) q = 1;
                    if (row == 4 || row == 5) q = 0;
                }
            }
        }
        for (int j = 0; j < 5; ++j) {
            for (int k = 0; k < 8; ++k) {
                auto & a = vy[m*ny+j*sy+k];
                const float d = 0.0005f*(1+rng()%16);
                a.ds = __halves2half2(__float2half(d),__float2half(0.f));
                for (auto & q : a.qs) {
                    q = int(rng() & 255)-128;
                    if (!m && j < 2) q = j ? -127 : 127;
                }
            }
        }
    }
    auto * x = allocate(vx.size(), vx.data());
    auto * y = allocate(vy.size(), vy.data());
    std::vector<float> ref(matrices106*nd), test(ref.size());
    auto * dst = allocate<float>(ref.size());
    cudaStream_t stream;
    CHECK(cudaStreamCreateWithFlags(&stream,cudaStreamNonBlocking));
    cudaGraphExec_t exec[modes106];
    for (int mode = 0; mode < modes106; ++mode) {
        cudaGraph_t graph;
        CHECK(cudaStreamBeginCapture(stream,cudaStreamCaptureModeGlobal));
        for (int m = 0; m < matrices106; ++m) {
            const auto * w = x + m*nx;
            const auto * a = y + m*ny;
            auto * out = dst + m*nd + guard106;
            if (mode == 0) {
                const uint3 one = make_uint3(1,0,1);
                mul_mat_vec_q<GGML_TYPE_Q8_0,5,false,false,false><<<dim3(4096,1,1),dim3(32,2,1),0,stream>>>(
                    w,a,nullptr,ggml_cuda_mm_fusion_args_device{},out,256,make_uint3(0,0,0),
                    sx,sy,sd,one,nx,ny,5*sd,one,nx,ny,5*sd,0);
            }
@LAUNCHES@
        }
        CHECK(cudaStreamEndCapture(stream,&graph));
        CHECK(cudaGraphInstantiate(&exec[mode],graph,nullptr,nullptr,0));
        CHECK(cudaGraphDestroy(graph));
    }
    int matched = 0, guards = 0, zeros = 0;
    for (int mode = 0; mode < modes106; ++mode) {
        CHECK(cudaMemsetAsync(dst,0xff,ref.size()*sizeof(float),stream));
        CHECK(cudaGraphLaunch(exec[mode],stream));
        CHECK(cudaStreamSynchronize(stream));
        auto & result = mode ? test : ref;
        CHECK(cudaMemcpy(result.data(),dst,result.size()*sizeof(float),cudaMemcpyDeviceToHost));
        for (int i = 0; i < int(result.size()); ++i) {
            const int offset = i%nd - guard106;
            if (offset < 0 || offset >= 5*sd || offset%sd >= rows106) {
                uint32_t bits;
                std::memcpy(&bits,&result[i],sizeof(bits));
                if (bits != 0xffffffffu) {
                    std::fprintf(stderr,"Output guard changed at mode=%d i=%d\n",mode,i);
                    std::exit(1);
                }
                ++guards;
                continue;
            }
            if (!std::isfinite(result[i]) || (mode && std::memcmp(&result[i],&ref[i],sizeof(float)))) {
                std::fprintf(stderr,"Mismatch seed=%d layout=%d mode=%d i=%d\n",pass,layout,mode,i);
                std::exit(1);
            }
            if (offset%sd < 6) {
                if (result[i] != 0.f) std::exit(1);
                if (mode) ++zeros;
            }
            if (mode) ++matched;
        }
    }
    std::printf("parity %d %d %d %d %d\n",pass,layout,matched,guards,zeros);
    if (layout == 1) {
        cudaEvent_t first, last;
        CHECK(cudaEventCreate(&first));
        CHECK(cudaEventCreate(&last));
        for (int r = -modes106; r < 24; ++r) {
            int ns[modes106];
            for (int j = 0; j < modes106; ++j) {
                const int mode = ((pass ? modes106-j : j)+r+modes106)%modes106;
                CHECK(cudaEventRecord(first,stream));
                CHECK(cudaGraphLaunch(exec[mode],stream));
                CHECK(cudaEventRecord(last,stream));
                CHECK(cudaEventSynchronize(last));
                float ms;
                CHECK(cudaEventElapsedTime(&ms,first,last));
                ns[mode] = int(ms*1000000.f/matrices106+0.5f);
            }
            if (r >= 0) {
                std::printf("timing %d %d",pass,r);
                for (int t : ns) std::printf(" %d",t);
                std::puts("");
            }
        }
        CHECK(cudaEventDestroy(first));
        CHECK(cudaEventDestroy(last));
    }
    // Check immutable inputs, including every padded block.
    std::vector<block_q8_0> wx(vx.size());
    std::vector<block_q8_1> ay(vy.size());
    CHECK(cudaMemcpy(wx.data(),x,vx.size()*sizeof(block_q8_0),cudaMemcpyDeviceToHost));
    CHECK(cudaMemcpy(ay.data(),y,vy.size()*sizeof(block_q8_1),cudaMemcpyDeviceToHost));
    if (std::memcmp(wx.data(),vx.data(),vx.size()*sizeof(block_q8_0)) ||
        std::memcmp(ay.data(),vy.data(),vy.size()*sizeof(block_q8_1))) std::exit(1);
    for (auto g : exec) CHECK(cudaGraphExecDestroy(g));
    CHECK(cudaStreamDestroy(stream));
    CHECK(cudaFree(x));
    CHECK(cudaFree(y));
    CHECK(cudaFree(dst));
}

int main() {
    for (int pass = 0; pass < 2; ++pass) {
        trial106(pass,0,8,8,8192);
        trial106(pass,1,8,16,8192);
        trial106(pass,2,10,19,8203);
    }
    std::puts("complete");
}
