
template<class Kernel>
static void resources(int mode, Kernel kernel) {
    cudaFuncAttributes attr{};
    CHECK(cudaFuncGetAttributes(&attr, kernel));
    printf("resources %d %d %zu %zu\n", mode, attr.numRegs, attr.sharedSizeBytes, attr.localSizeBytes);
}

int main() {
    resources(0, mul_mat_vec_q_moe<GGML_TYPE_IQ2_XXS,2,true,2>);
    resources(1, fused2048<false>);
    resources(2, fused2048<true>);

    constexpr int rows = 512, cols = 2048, steps = cols / QK_K, width = cols / QK8_1;
    constexpr int gap = routes + 1, count = rows * tokens * routes;
    std::mt19937 rng(121227);
    std::vector<block_iq2_xxs> vx(bank*2);
    for (auto &x : vx) {
        auto * bytes = reinterpret_cast<unsigned char *>(&x);
        for (size_t j = 0; j < sizeof(x); ++j) bytes[j] = rng() & 255;
        x.d = __float2half(0.00005f*(1 + rng()%12));
    }
    std::vector<block_q8_1> vy(2*width*tokens);
    for (auto &q : vy) {
        q.ds = __halves2half2(__float2half(0.001f), __float2half(0.f));
        for (auto &a : q.qs) a = int(rng()&255)-128;
    }
    auto * x = allocate(vx.size(), vx.data());
    auto * y = allocate(vy.size(), vy.data());
    int iv[gap*tokens];
    int * ids = allocate<int>(gap*tokens);
    float * a = allocate<float>(count), * b = allocate<float>(count);
    ggml_cuda_mm_fusion_args_device fusion{};
    fusion.gate = x+bank;
    fusion.glu_op = GGML_GLU_OP_SWIGLU;
    auto launch = [&](int mode, int n, int stride, int ystride) {
        dim3 grid(rows/2,routes), nt(32,n);
        if (mode == 0) {
            mul_mat_vec_q_moe<GGML_TYPE_IQ2_XXS,2,true,2><<<grid,nt>>>(
                x,y,ids,fusion,a,cols,make_uint3(1,0,1),rows,
                steps,ystride,rows*routes,rows*steps,width,rows,n,stride);
        } else if (mode == 1) {
            fused2048<false><<<grid,nt>>>(x,y,ids,x+bank,b,steps,ystride,rows*routes,rows*steps,rows,stride);
        } else {
            fused2048<true><<<grid,nt>>>(x,y,ids,x+bank,b,steps,ystride,rows*routes,rows*steps,rows,stride);
        }
    };

    std::vector<float> ref(count), now(count);
    for (int n = 2; n <= 4; ++n) {
        const int size = rows*routes*n;
        for (int padded = 1; padded >= 0; --padded) {
            for (int i = 0; i < gap*tokens; ++i)
                iv[i] = padded ? (i%7==0 ? -1 : i%11) : (i*13)%32;
            CHECK(cudaMemcpy(ids,iv,sizeof(iv),cudaMemcpyHostToDevice));
            for (int m = 0; m < 3; ++m) {
                CHECK(cudaMemset(m ? b : a, 0xff, size*sizeof(float)));
                launch(m,n,padded ? gap : routes,padded ? width*2 : width);
                CHECK(cudaGetLastError());
                CHECK(cudaMemcpy(m ? now.data() : ref.data(),m ? b : a,size*sizeof(float),cudaMemcpyDeviceToHost));
                if (m) for (int i = 0; i < size; ++i) {
                    if (!std::isfinite(ref[i]) || std::memcmp(&ref[i], &now[i], sizeof(float))) {
                        fprintf(stderr,"Mismatch n=%d padded=%d mode=%d i=%d\n",n,padded,m,i);
                        return 1;
                    }
                }
            }
        }
        printf("parity %d %d\n", n, size*4);
    }

    // Dense IDs left by the last parity check. Rotate the order for every triplet.
    cudaEvent_t first, last;
    CHECK(cudaEventCreate(&first));
    CHECK(cudaEventCreate(&last));
    for (int n = 2; n <= 4; ++n) {
        for (int r = -3; r < 18; ++r) {
            float us[3];
            for (int j = 0; j < 3; ++j) {
                const int m = (j+r+3)%3;
                CHECK(cudaEventRecord(first));
                for (int k = 0; k < 8; ++k) launch(m,n,routes,width);
                CHECK(cudaGetLastError());
                CHECK(cudaEventRecord(last));
                CHECK(cudaEventSynchronize(last));
                float ms;
                CHECK(cudaEventElapsedTime(&ms,first,last));
                us[m] = ms*125;
            }
            if (r >= 0) printf("timing %d %d %.3f %.3f %.3f\n",n,r,us[0],us[1],us[2]);
        }
    }
    CHECK(cudaEventDestroy(first));
    CHECK(cudaEventDestroy(last));
    CHECK(cudaFree(a)); CHECK(cudaFree(b)); CHECK(cudaFree(ids)); CHECK(cudaFree(x)); CHECK(cudaFree(y));
    puts("complete");
}
