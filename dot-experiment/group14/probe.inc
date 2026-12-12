static_assert(tokens == 5 && routes == 8 && QK_K == 256 && QK8_1 == 32);
constexpr int modes14 = 5;
constexpr int rows14 = 512, count14 = rows14*routes*tokens;

template<class Kernel>
static void resources14(int mode, Kernel fn) {
    cudaFuncAttributes attr{};
    CHECK(cudaFuncGetAttributes(&attr,fn));
    printf("resources %d %d %zu %zu\n",mode,attr.numRegs,attr.sharedSizeBytes,attr.localSizeBytes);
}

static void run14(int pass) {
    constexpr int stride = 2048/QK_K, width = 2048/QK8_1;
    std::mt19937 rng(141218 + pass*313);
    std::vector<block_iq2_xxs> vx(bank*2);
    for (auto &q : vx) {
        auto * p = reinterpret_cast<unsigned char *>(&q);
        for (size_t j=0; j<sizeof(q); ++j) p[j] = rng()&255;
        q.d = __float2half(0.00005f*(1+rng()%12));
    }
    std::vector<block_q8_1> vy(2*width*tokens);
    for (auto &q : vy) {
        q.ds = __halves2half2(__float2half(0.0001f*(1+rng()%16)),__float2half(0.f));
        for (auto &v : q.qs) v = int(rng()&255)-128;
    }
    auto * x = allocate(vx.size(),vx.data());
    auto * y = allocate(vy.size(),vy.data());
    auto * ids = allocate<int>((routes+1)*tokens);
    auto * plan = allocate<int2>(routes*tokens);
    auto * dst = allocate<float>(count14);
    auto launch = [&](int mode, bool padded) {
        const int sy = padded ? 2*width : width, gap = routes+int(padded);
        if (mode == 0) {
            clustered2048<4,1,2><<<dim3(64,routes,tokens),dim3(32,4)>>>(
                x,y,ids,x+bank,dst,stride,sy,rows14*routes,rows14*stride,rows14,gap);
            return;
        }
        // Rebuild on the GPU on every measured launch, even when routes repeat.
        plan14<<<1,64>>>(ids,gap,plan);
#define TILE(w,b,u) grouped14<w,b,u><<<dim3(256/w,routes,tokens),dim3(32,w)>>>(x,y,plan,x+bank,dst,stride,sy,rows14*routes,rows14*stride,rows14)
        switch (mode) {
            case 1: TILE(4,7,1); break;
            case 2: TILE(4,1,2); break;
            case 3: TILE(4,8,2); break;
            case 4: TILE(8,3,1); break;
        }
#undef TILE
    };

    int perm[40], iv[(routes+1)*tokens];
    for (int i=0; i<40; ++i) perm[i]=i;
    std::vector<float> ref(count14), test(count14);
    cudaEvent_t begin,end;
    CHECK(cudaEventCreate(&begin)); CHECK(cudaEventCreate(&end));
    for (int distinct : {0,16,20,24,28,32,40}) {
        const bool padded = distinct==0;
        const int gap = routes+int(padded);
        for (int skew=0; skew<1+int(!padded && distinct<40); ++skew) {
            std::shuffle(perm,perm+40,rng);
            std::fill(iv,iv+45,-1);
            int used[40] = {};
            for (int t=0; t<tokens; ++t) {
                for (int r=0; r<routes; ++r) {
                    const int i = t*routes+r;
                    const int hot = (40-distinct)/4;
                    const int k = padded ? (i%7==0 ? -1 : i%11) :
                                  skew ? (r<hot ? r : t*(8-hot)+r) : i%distinct;
                    if (k >= 0) {
                        ++used[k];
                        iv[t*gap+r] = perm[k];
                    }
                }
                std::shuffle(iv+t*gap,iv+t*gap+routes,rng);
            }
            int npairs=0, unique=0;
            for (int h : used) { npairs += h/2; unique += h>0; }
            if (!padded && unique!=distinct) std::exit(3);
            CHECK(cudaMemcpy(ids,iv,sizeof(iv),cudaMemcpyHostToDevice));
            for (int m=0; m<modes14; ++m) {
                CHECK(cudaMemset(dst,0xff,count14*sizeof(float)));
                launch(m,padded);
                CHECK(cudaGetLastError());
                CHECK(cudaMemcpy(m ? test.data() : ref.data(),dst,count14*sizeof(float),cudaMemcpyDeviceToHost));
                if (m) for (int i=0; i<count14; ++i) {
                    if (!std::isfinite(ref[i]) || std::memcmp(&ref[i],&test[i],sizeof(float))) {
                        std::fprintf(stderr,"Mismatch pass=%d distinct=%d skew=%d mode=%d offset=%d\n",pass,distinct,skew,m,i);
                        std::exit(1);
                    }
                }
            }
            printf("parity %d %d %d %d %d\n",pass,distinct,skew,npairs,(modes14-1)*count14);
            if (padded) continue;
            for (int r=-modes14; r<20; ++r) {
                int ns[modes14];
                for (int j=0; j<modes14; ++j) {
                    const int m = (r+modes14+(pass ? modes14-j : j))%modes14;
                    CHECK(cudaEventRecord(begin));
                    for (int i=0; i<8; ++i) launch(m,false);
                    CHECK(cudaGetLastError());
                    CHECK(cudaEventRecord(end)); CHECK(cudaEventSynchronize(end));
                    float ms;
                    CHECK(cudaEventElapsedTime(&ms,begin,end));
                    ns[m] = int(ms*125000.f+0.5f);
                }
                if (r>=0) {
                    printf("timing %d %d %d %d",pass,distinct,skew,r);
                    for (int v : ns) printf(" %d",v);
                    puts("");
                }
            }
        }
    }
    CHECK(cudaEventDestroy(begin)); CHECK(cudaEventDestroy(end));
    CHECK(cudaFree(dst)); CHECK(cudaFree(plan)); CHECK(cudaFree(ids)); CHECK(cudaFree(x)); CHECK(cudaFree(y));
}

int main() {
    resources14(0,clustered2048<4,1,2>);
    resources14(1,grouped14<4,7,1>);
    resources14(2,grouped14<4,1,2>);
    resources14(3,grouped14<4,8,2>);
    resources14(4,grouped14<8,3,1>);
    for (int pass=0; pass<2; ++pass) run14(pass);
    puts("complete");
}
