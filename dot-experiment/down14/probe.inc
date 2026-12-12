static_assert(tokens == 5 && routes == 8 && MMVQ_MAX_BATCH_SIZE == 8);
constexpr int mixed[40] = {
    0,1,2,3,4,5,6,7, 0,1,2,8,9,10,11,12, 0,1,3,4,8,9,13,14,
    0,2,5,6,10,15,16,17, 0,7,18,19,20,21,22,23
};

template<ggml_type type, class X>
void trial(const char * name, int pass, std::mt19937 & rng) {
    constexpr int rows=2048, cols=512, width=routes*cols/QK8_1, steps=cols/QK_K;
    constexpr int count=rows*40, modes=4;
    std::vector<X> weights(bank);
    for (auto & block : weights) {
        auto * p = reinterpret_cast<unsigned char *>(&block);
        for (size_t i = 0; i < sizeof(X); ++i) p[i] = rng() & 255;
        block.d = __float2half(0.00005f * (1 + rng()%12));
    }
    std::vector<block_q8_1> inputs(tokens*2*width);
    for (auto & block : inputs) {
        block.ds = __halves2half2(__float2half(0.0005f*(1+rng()%8)), __float2half(0.f));
        for (auto & q : block.qs) q = int(rng()&255)-128;
    }
    auto * x = allocate(weights.size(), weights.data());
    auto * y = allocate(inputs.size(), inputs.data());
    auto * ids = allocate<int>(45);
    auto * plan = allocate<int2>(40);
    auto * a = allocate<float>(count);
    auto * b = allocate<float>(count);
    auto launch = [&](int mode,int stride,int sy) {
        if (!mode) {
            t7_down_five<type,false><<<dim3(rows/2,routes),dim3(32,tokens)>>>(
                x,y,ids,a,steps,sy,rows*routes,rows*steps,cols/32,rows,stride);
            return;
        }
        // Rebuild from device IDs on every launch, including inside event timing.
        if (mode >= 2) pair_routes<<<1,64>>>(ids,stride,plan);
#define TILE(w,groups,mult) reuse_down<type,w><<<dim3(rows/(2*mult),groups),dim3(32,w ? w : 5)>>>( \
            x,y,ids,plan,b,steps,sy,rows*routes,rows*steps,cols/32,rows,stride)
        if (mode == 1) TILE(0,8,1);
        if (mode == 2) TILE(4,40,4);
        if (mode == 3) TILE(8,40,8);
#undef TILE
    };
    cudaEvent_t first,last;
    CHECK(cudaEventCreate(&first)); CHECK(cudaEventCreate(&last));
    std::vector<float> ref(count),test(count);
    for (int unique : {0,8,24,40}) {
        const int stride = unique < 24 ? 9 : 8, sy = unique < 24 ? width*2 : width;
        int perm[40], iv[45], order[tokens] = {0,1,2,3,4};
        for (int i=0; i<40; ++i) perm[i] = i;
        for (int & v : iv) v = -9;
        std::shuffle(perm,perm+40,rng);
        std::shuffle(order,order+tokens,rng);
        for (int t=0; t<tokens; ++t) {
            int * row = iv + t*stride;
            for (int r=0; r<routes; ++r) {
                const int i = order[t]*routes+r;
                const int id = unique == 40 ? i : unique == 8 ? r : mixed[i];
                row[r] = unique == 0 && i%3 == 0 ? -1-(i%2) : perm[id];
            }
            std::shuffle(row,row+routes,rng);
        }
        CHECK(cudaMemcpy(ids,iv,sizeof(iv),cudaMemcpyHostToDevice));
        int matched = 0;
        for (int m=0; m<modes; ++m) {
            CHECK(cudaMemset(m ? b : a,0xff,count*sizeof(float)));
            launch(m,stride,sy);
            CHECK(cudaGetLastError());
            CHECK(cudaMemcpy(m ? test.data() : ref.data(), m ? b : a,count*sizeof(float),cudaMemcpyDeviceToHost));
            if (m) for (int i=0; i<count; ++i) {
                if (!std::isfinite(ref[i]) || std::memcmp(&ref[i],&test[i],sizeof(float))) {
                    fprintf(stderr,"Mismatch %s case=%d mode=%d i=%d\n",name,unique,m,i);
                    std::exit(1);
                }
                ++matched;
            }
        }
        printf("parity %s %d %d %d\n",name,pass,unique,matched);
        if (unique < 24) continue;
        for (int r=-modes; r<20; ++r) {
            int ns[modes];
            for (int j=0; j<modes; ++j) {
                const int m = (j+r+modes)%modes;
                CHECK(cudaEventRecord(first));
                for (int k=0;k<8;++k) launch(m,stride,sy);
                CHECK(cudaGetLastError());
                CHECK(cudaEventRecord(last)); CHECK(cudaEventSynchronize(last));
                float ms;
                CHECK(cudaEventElapsedTime(&ms,first,last));
                ns[m] = int(ms*125000.f+0.5f);
            }
            if (r>=0) printf("timing %s %d %d %d %d %d %d %d\n",
                             name,pass,unique,r,ns[0],ns[1],ns[2],ns[3]);
        }
    }
    CHECK(cudaEventDestroy(first)); CHECK(cudaEventDestroy(last));
    CHECK(cudaFree(a)); CHECK(cudaFree(b)); CHECK(cudaFree(ids));
    CHECK(cudaFree(plan)); CHECK(cudaFree(x)); CHECK(cudaFree(y));
}

int main() {
    for (int pass=0; pass<2; ++pass) {
        std::mt19937 rng(pass ? 141719 : 141113);
        trial<GGML_TYPE_IQ2_XS,block_iq2_xs>("xs",pass,rng);
        trial<GGML_TYPE_IQ2_S,block_iq2_s>("s",pass,rng);
    }
    puts("complete");
}
