
static_assert(tokens == 5 && routes == 8 && QK_K == 256);
constexpr int modes = 7;

template<class Kernel>
static void resources(int mode, Kernel fn) {
    cudaFuncAttributes attr{};
    CHECK(cudaFuncGetAttributes(&attr, fn));
    printf("resources %d %d %zu %zu\n",mode,attr.numRegs,attr.sharedSizeBytes,attr.localSizeBytes);
}

static __global__ void check_dots(const block_iq1_m *x, const block_q8_1 *y, float *result) {
    const int i = blockIdx.x*128 + threadIdx.x;
    const int block = i >> 3, lane = i&7;
    const auto * v = y+8*(block%8);
    const float a = vec_dot_iq1_m_q8_1(x,v,block,lane);
    const float b = selector_iq1_m(x,v,block,lane,iq1_selectors);
    result[i] = isfinite(a) && __float_as_uint(a)==__float_as_uint(b) ? 1.f : 0.f;
}

static void trial(int n, int pass, int &winner) {
    constexpr int rows=512, stride=2048/QK_K, width=2048/QK8_1;
    const int count=rows*routes*n;
    std::mt19937 rng(131729+pass*37+n);
    std::vector<block_iq1_m> vx(bank*2);
    for (size_t i=0; i<vx.size(); ++i) {
        auto &q = vx[i];
        for (int j=0; j<32; ++j) {
            // A permutation of all grid/shift combinations at every group offset.
            const unsigned idx = i<4096 ? ((i+503*j+pass*97)&4095) : (rng()&4095);
            q.qs[j] = idx & 255;
            if (j%2==0) q.qh[j/2] = idx >> 8;
            else q.qh[j/2] |= (idx >> 8) << 4;
        }
        const __half h = __float2half(0.00005f*(1+rng()%12));
        uint16_t scale;
        std::memcpy(&scale,&h,sizeof(scale));
        for (int j=0; j<4; ++j) {
            const uint16_t sc = (rng()&4095) | (((scale >> (4*j)) & 15)<<12);
            std::memcpy(q.scales+2*j,&sc,sizeof(sc));
        }
    }
    std::vector<block_q8_1> vy(2*width*tokens);
    for (auto &q : vy) {
        q.ds = __halves2half2(__float2half(0.001f), __float2half(0.f));
        for (auto &v : q.qs) v = int(rng()&255)-128;
    }
    for (auto &v : vy[0].qs) v = -128;
    for (auto &v : vy[1].qs) v = 127;
    auto * x = allocate(vx.size(),vx.data());
    auto * y = allocate(vy.size(),vy.data());
    int iv[(routes+1)*tokens];
    auto * ids = allocate<int>((routes+1)*tokens);
    auto * dst = allocate<float>(count);
    std::vector<float> dots(4096*8);
    float * device = allocate<float>(dots.size());
    check_dots<<<256,128>>>(x,y,device);
    CHECK(cudaGetLastError());
    CHECK(cudaMemcpy(dots.data(),device,dots.size()*sizeof(float),cudaMemcpyDeviceToHost));
    CHECK(cudaFree(device));
    for (float ok : dots) if (ok != 1.0f) {
        fprintf(stderr,"IQ1_M dot mismatch\n");
        std::exit(1);
    }
    printf("dots %d %d %zu\n",pass,n,dots.size());
    ggml_cuda_mm_fusion_args_device fusion{};
    fusion.gate = x+bank;
    fusion.glu_op = GGML_GLU_OP_SWIGLU;
    auto launch = [&](int m, bool padded) {
        const int sy = padded ? 2*width : width, gap = routes+int(padded);
#define FUSED_ARGS x,y,ids,x+bank,dst,stride,sy,rows*routes,rows*stride,rows,gap
#define TILE(w,s,m) iq1_gate<w,s,m><<<dim3(256/w,routes,n),dim3(32,w)>>>(FUSED_ARGS)
        switch (m) {
            case 0:
                mul_mat_vec_q_moe<GGML_TYPE_IQ1_M,2,true,false><<<dim3(256,routes),dim3(32,n)>>>(
                    x,y,ids,fusion,dst,2048,make_uint3(1,0,1),rows,stride,sy,rows*routes,
                    rows*stride,width,rows,n,gap);
                break;
            case 1: TILE(4,2,0); break;
            case 2: TILE(4,1,1); break;
            case 3: TILE(4,2,1); break;
            case 4: TILE(4,2,2); break;
            case 5: TILE(8,1,2); break;
            case 6: TILE(8,2,2); break;
        }
#undef TILE
#undef FUSED_ARGS
    };

    const int limit = pass ? 2 : modes;
    auto variant = [&](int i) { return pass && i==1 ? winner : i; };
    std::vector<float> ref(count), test(count);
    for (bool pad : {true,false}) {
        for (int i=0; i<(routes+1)*tokens; ++i)
            iv[i] = pad ? (i%7==0 ? -1 : i%11) : (i*(pass ? 7 : 13))%(tokens*routes);
        CHECK(cudaMemcpy(ids,iv,sizeof(iv),cudaMemcpyHostToDevice));
        for (int j=0; j<limit; ++j) {
            CHECK(cudaMemset(dst,0xff,count*sizeof(float)));
            launch(variant(j),pad);
            CHECK(cudaGetLastError());
            CHECK(cudaMemcpy(j ? test.data() : ref.data(),dst,count*sizeof(float),cudaMemcpyDeviceToHost));
            if (j) for (int i=0; i<count; ++i) {
                if (!std::isfinite(ref[i]) || std::memcmp(&ref[i],&test[i],sizeof(float))) {
                    fprintf(stderr,"Mismatch n=%d mode=%d i=%d\n",n,variant(j),i);
                    std::exit(1);
                }
            }
        }
    }
    printf("parity %d %d %d\n",pass,n,2*(limit-1)*count);
    cudaEvent_t first,last;
    CHECK(cudaEventCreate(&first)); CHECK(cudaEventCreate(&last));
    int ns[modes][20];
    const int reps = pass ? 20 : 14;
    for (int r=-limit; r<reps; ++r) {
        for (int j=0; j<limit; ++j) {
            const int col = (j+r+limit)%limit;
            const int m = variant(col);
            CHECK(cudaEventRecord(first));
            for (int i=0; i<8; ++i) launch(m,false);
            CHECK(cudaGetLastError());
            CHECK(cudaEventRecord(last)); CHECK(cudaEventSynchronize(last));
            float ms;
            CHECK(cudaEventElapsedTime(&ms,first,last));
            if (r>=0) ns[col][r] = int(ms*125000.f+0.5f);
        }
        if (r>=0) {
            printf("timing %d %d %d",pass,n,r);
            for (int j=0; j<limit; ++j) printf(" %d",ns[j][r]);
            puts("");
        }
    }
    if (!pass) {
        int best = 0;
        for (int m=1; m<modes; ++m) {
            std::sort(ns[m],ns[m]+reps);
            const int elapsed = ns[m][6]+ns[m][7];
            if (m == 1 || elapsed < best) {
                best = elapsed;
                winner = m;
            }
        }
        printf("selected %d %d\n",n,winner);
    }
    CHECK(cudaEventDestroy(first)); CHECK(cudaEventDestroy(last));
    CHECK(cudaFree(dst)); CHECK(cudaFree(ids)); CHECK(cudaFree(x)); CHECK(cudaFree(y));
}

int main() {
    resources(0,mul_mat_vec_q_moe<GGML_TYPE_IQ1_M,2,true,false>);
    resources(1,iq1_gate<4,2,0>);
    resources(2,iq1_gate<4,1,1>);
    resources(3,iq1_gate<4,2,1>);
    resources(4,iq1_gate<4,2,2>);
    resources(5,iq1_gate<8,1,2>);
    resources(6,iq1_gate<8,2,2>);
    int selected[6] = {};
    for (int p=0; p<2; ++p) {
        for (int n : {5,4}) trial(n,p,selected[n]);
    }
    puts("complete");
}
