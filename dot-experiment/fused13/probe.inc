
static_assert(tokens == 5 && routes == 8 && QK_K == 256);
constexpr int modes = 7;

template<class Kernel>
static void resources(int mode, Kernel fn) {
    cudaFuncAttributes attr{};
    CHECK(cudaFuncGetAttributes(&attr, fn));
    printf("resources %d %d %zu %zu\n",mode,attr.numRegs,attr.sharedSizeBytes,attr.localSizeBytes);
}

static void trial(int n, int pass, int &winner) {
    constexpr int rows=512, stride=2048/QK_K, width=2048/QK8_1;
    const int count=rows*routes*n;
    std::mt19937 rng(131415+pass*37+n);
    std::vector<block_iq2_xxs> vx(bank*2);
    for (auto &q : vx) {
        auto * p = reinterpret_cast<unsigned char *>(&q);
        for (size_t j=0; j<sizeof(q); ++j) p[j] = rng()&255;
        q.d = __float2half(0.00005f*(1+rng()%12));
    }
    std::vector<block_q8_1> vy(2*width*tokens);
    for (auto &q : vy) {
        q.ds = __halves2half2(__float2half(0.001f), __float2half(0.f));
        for (auto &v : q.qs) v = int(rng()&255)-128;
    }
    auto * x = allocate(vx.size(),vx.data());
    auto * y = allocate(vy.size(),vy.data());
    int iv[(routes+1)*tokens];
    auto * ids = allocate<int>((routes+1)*tokens);
    auto * dst = allocate<float>(count);
    auto launch = [&](int m, bool padded) {
        const int sy = padded ? 2*width : width, gap = routes+int(padded);
#define FUSED_ARGS x,y,ids,x+bank,dst,stride,sy,rows*routes,rows*stride,rows,gap
#define TILE(w,b,u) clustered2048<w,b,u><<<dim3((256+w-1)/w,routes,n),dim3(32,w)>>>(FUSED_ARGS)
        switch (m) {
            case 0:
                if (n==5) fused2048_five<true><<<dim3(256,routes),dim3(32,n)>>>(FUSED_ARGS);
                else fused2048<true><<<dim3(256,routes),dim3(32,n)>>>(FUSED_ARGS);
                break;
            case 1: TILE(4,1,1); break;
            case 2: TILE(6,1,1); break;
            case 3: TILE(8,1,1); break;
            case 4: TILE(4,9,1); break;
            case 5: TILE(4,10,1); break;
            case 6: TILE(4,1,2); break;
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
    resources(0,fused2048_five<true>);
    resources(1,clustered2048<4,1,1>);
    resources(2,clustered2048<6,1,1>);
    resources(3,clustered2048<8,1,1>);
    resources(4,clustered2048<4,9,1>);
    resources(5,clustered2048<4,10,1>);
    resources(6,clustered2048<4,1,2>);
    resources(7,fused2048<true>);
    int selected[6] = {};
    for (int p=0; p<2; ++p) {
        for (int n : {5,4}) trial(n,p,selected[n]);
    }
    puts("complete");
}
