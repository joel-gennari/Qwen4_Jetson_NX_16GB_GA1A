
template<ggml_type type, class X>
struct Fixture {
    static constexpr int rows = 2048, cols = 512, steps = cols/QK_K, width = routes*cols/QK8_1;
    static constexpr int gap = routes+1, count = rows*tokens*routes;
    const char * label;
    X * x;
    block_q8_1 * y;
    int * ids;
    float * a, * b;

    template<class Kernel>
    void attributes(int mode, Kernel fn) {
        cudaFuncAttributes attr{};
        CHECK(cudaFuncGetAttributes(&attr, fn));
        printf("resources %s %d %d %zu %zu\n",label,mode,attr.numRegs,attr.sharedSizeBytes,attr.localSizeBytes);
    }

    Fixture(const char * name, std::mt19937 &rng) : label(name) {
        attributes(0,t7_down<type,false>);
        attributes(1,grouped_down<type,1>);
        attributes(2,grouped_down<type,2>);
        attributes(3,grouped_down<type,3>);
        std::vector<X> vx(bank);
        for (auto &q : vx) {
            auto * bytes = reinterpret_cast<unsigned char *>(&q);
            for (size_t i = 0; i < sizeof(q); ++i) bytes[i] = rng() & 255;
            q.d = __float2half(0.00005f*(1 + rng()%12));
        }
        std::vector<block_q8_1> vy(2*width*tokens);
        for (auto &q : vy) {
            q.ds = __halves2half2(__float2half(0.001f), __float2half(0.f));
            for (auto &val : q.qs) val = int(rng()&255)-128;
        }
        x = allocate(vx.size(),vx.data());
        y = allocate(vy.size(),vy.data());
        ids = allocate<int>(gap*tokens);
        a = allocate<float>(count);
        b = allocate<float>(count);
    }

    ~Fixture() {
        CHECK(cudaFree(a)); CHECK(cudaFree(b)); CHECK(cudaFree(ids)); CHECK(cudaFree(x)); CHECK(cudaFree(y));
    }

    void launch(int mode, int n, int stride, int ystride) {
        if (mode == 0) {
            t7_down<type,false><<<dim3(rows/2,routes),dim3(32,n)>>>(
                x,y,ids,a,steps,ystride,rows*routes,rows*steps,cols/QK8_1,rows,stride);
        } else {
            auto candidate = [&](auto choice) {
                constexpr int m = decltype(choice)::value;
                grouped_down<type,m><<<dim3(rows/16,routes,n),dim3(32,8)>>>(
                    x,y,ids,b,steps,ystride,rows*routes,rows*steps,cols/QK8_1,rows,stride);
            };
            if (mode == 1) candidate(std::integral_constant<int,1>{});
            if (mode == 2) candidate(std::integral_constant<int,2>{});
            if (mode == 3) candidate(std::integral_constant<int,3>{});
        }
    }

    void parity() {
        std::vector<float> ref(count), now(count);
        int iv[gap*tokens];
        for (int n = 2; n <= 4; ++n) {
            const int size = rows*routes*n;
            for (int padded = 1; padded >= 0; --padded) {
                for (int i = 0; i < gap*tokens; ++i)
                    iv[i] = padded ? (i%7==0 ? -1 : i%11) : (i*13)%32;
                CHECK(cudaMemcpy(ids,iv,sizeof(iv),cudaMemcpyHostToDevice));
                for (int m = 0; m < 4; ++m) {
                    CHECK(cudaMemset(m ? b : a, 0xff, size*sizeof(float)));
                    launch(m,n,padded ? gap : routes,padded ? width*2 : width);
                    CHECK(cudaGetLastError());
                    CHECK(cudaMemcpy(m ? now.data() : ref.data(),m ? b : a,size*sizeof(float),cudaMemcpyDeviceToHost));
                    if (m) for (int i = 0; i < size; ++i) {
                        if (!std::isfinite(ref[i]) || std::memcmp(&ref[i], &now[i], sizeof(float))) {
                            fprintf(stderr,"Mismatch %s n=%d padded=%d mode=%d i=%d\n",label,n,padded,m,i);
                            std::exit(1);
                        }
                    }
                }
            }
            printf("parity %s %d %d\n",label,n,size*6);
        }
    }

    void time_dense() {
        // Last parity iteration leaves dense IDs on the device.
        cudaEvent_t first, last;
        CHECK(cudaEventCreate(&first)); CHECK(cudaEventCreate(&last));
        for (int n = 2; n <= 4; ++n) {
            for (int r = -4; r < 20; ++r) {
                float us[4];
                for (int j = 0; j < 4; ++j) {
                    const int m = (j+r+4)%4;
                    CHECK(cudaEventRecord(first));
                    for (int k = 0; k < 8; ++k) launch(m,n,routes,width);
                    CHECK(cudaGetLastError());
                    CHECK(cudaEventRecord(last)); CHECK(cudaEventSynchronize(last));
                    float ms;
                    CHECK(cudaEventElapsedTime(&ms,first,last));
                    us[m] = ms*125;
                }
                if (r >= 0) printf("timing %s %d %d %.3f %.3f %.3f %.3f\n",label,n,r,us[0],us[1],us[2],us[3]);
            }
        }
        CHECK(cudaEventDestroy(first)); CHECK(cudaEventDestroy(last));
    }
};

int main() {
    std::mt19937 rng(121227);
    Fixture<GGML_TYPE_IQ2_XS,block_iq2_xs> xs("xs",rng);
    Fixture<GGML_TYPE_IQ2_S,block_iq2_s> s("s",rng);
    xs.parity(); s.parity();
    xs.time_dense(); s.time_dense();
    puts("complete");
}
