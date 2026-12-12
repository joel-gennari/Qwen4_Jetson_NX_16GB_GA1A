// Reuse the pinned synthetic probe's includes, five-position buffers and allocator.
static_assert(tokens == 5 && MMVQ_MAX_BATCH_SIZE == 8);

template<ggml_type type, class X, bool up>
void trial(const char * name, std::mt19937 & rng) {
    constexpr int rows = up ? 512 : 2048, cols = up ? 2048 : 512;
    constexpr int stride = cols / QK_K, width = (up ? 1 : routes) * cols / QK8_1;
    constexpr int count = rows * tokens * routes;
    std::vector<X> weights(bank * (up ? 2 : 1));
    for (auto & block : weights) {
        auto * p = reinterpret_cast<unsigned char *>(&block);
        for (size_t i = 0; i < sizeof(X); ++i) p[i] = rng() & 255;
        block.d = __float2half(0.00005f * (1 + rng()%12));
    }
    std::vector<block_q8_1> inputs(tokens*2*width);
    for (auto & block : inputs) {
        block.ds = __halves2half2(__float2half(0.001f), __float2half(0.f));
        for (auto & q : block.qs) q = int(rng()&255)-128;
    }
    auto * x = allocate(weights.size(), weights.data());
    auto * y = allocate(inputs.size(), inputs.data());
    int iv[tokens*(routes+1)];
    auto * ids = allocate<int>(tokens*(routes+1));
    auto * a = allocate<float>(count);
    auto * b = allocate<float>(count);
    ggml_cuda_mm_fusion_args_device fusion{};
    if constexpr (up) {
        fusion.gate = x+bank;
        fusion.glu_op = GGML_GLU_OP_SWIGLU;
    }
    auto launch = [&](bool candidate, bool pad) {
        const dim3 grid(rows/2,routes), nt(32,tokens);
        const int id_stride = routes+int(pad), sy = pad ? 2*width : width;
        if constexpr (up) {
            if (candidate) {
                fused2048_five<true><<<grid,nt>>>(x,y,ids,x+bank,b,stride,sy,rows*routes,rows*stride,rows,id_stride);
            } else {
                mul_mat_vec_q_moe<type,2,true,0><<<grid,nt>>>(x,y,ids,fusion,a,cols,make_uint3(1,0,1),
                    rows,stride,sy,rows*routes,rows*stride,cols/32,rows,tokens,id_stride);
            }
        } else if (candidate) {
            t7_down_five<type,false><<<grid,nt>>>(x,y,ids,b,stride,sy,rows*routes,rows*stride,cols/32,rows,id_stride);
        } else {
            t6_down<type><<<grid,nt>>>(x,y,ids,a,stride,sy,rows*routes,rows*stride,cols/32,rows,id_stride);
        }
    };

    std::vector<float> ref(count), test(count);
    for (bool pad : {true, false}) {
        for (int i=0; i<tokens*(routes+1); ++i) {
            iv[i] = pad ? (i%7==0 ? -1 : i%11) : (i*13)%(tokens*routes);
        }
        CHECK(cudaMemcpy(ids,iv,sizeof(iv),cudaMemcpyHostToDevice));
        CHECK(cudaMemset(a,0xff,count*sizeof(float)));
        CHECK(cudaMemset(b,0xff,count*sizeof(float)));
        launch(false,pad);
        CHECK(cudaGetLastError());
        launch(true,pad);
        CHECK(cudaGetLastError());
        CHECK(cudaMemcpy(ref.data(),a,count*sizeof(float),cudaMemcpyDeviceToHost));
        CHECK(cudaMemcpy(test.data(),b,count*sizeof(float),cudaMemcpyDeviceToHost));
        for (int i=0; i<count; ++i) {
            if (!std::isfinite(ref[i]) || std::memcmp(&ref[i],&test[i],sizeof(float))) {
                std::fprintf(stderr,"Mismatch %s pad=%d i=%d\n",name,int(pad),i);
                std::exit(1);
            }
        }
    }
    printf("parity %s %d\n",name,count*2);
    cudaEvent_t first,last;
    CHECK(cudaEventCreate(&first));
    CHECK(cudaEventCreate(&last));
    for (int r=-4; r<20; ++r) {
        float us[2];
        for (int j=0; j<2; ++j) {
            const int mode = (r+4+j)%2;
            CHECK(cudaEventRecord(first));
            for (int i=0; i<8; ++i) launch(mode,false);
            CHECK(cudaGetLastError());
            CHECK(cudaEventRecord(last));
            CHECK(cudaEventSynchronize(last));
            float ms;
            CHECK(cudaEventElapsedTime(&ms,first,last));
            us[mode] = ms*125;
        }
        if (r>=0) printf("timing %s %d %.3f %.3f\n",name,r,us[0],us[1]);
    }
    CHECK(cudaEventDestroy(first));
    CHECK(cudaEventDestroy(last));
    CHECK(cudaFree(a)); CHECK(cudaFree(b)); CHECK(cudaFree(ids)); CHECK(cudaFree(x)); CHECK(cudaFree(y));
}

int main() {
    std::mt19937 rng(121227);
    trial<GGML_TYPE_IQ2_XXS,block_iq2_xxs,true>("gate",rng);
    trial<GGML_TYPE_IQ2_XS,block_iq2_xs,false>("xs",rng);
    trial<GGML_TYPE_IQ2_S,block_iq2_s,false>("s",rng);
    puts("complete");
}
