    static_assert(maxrows == 248320);
    const dim3 grid(maxrows/16), threads(32,4);
    for (int n : {4,5}) {
        auto launch = [&](int mode) {
            if (mode) stripe2048<1184,3><<<grid,threads,18944>>>(x,y,b,n,maxrows);
            else single2048<4><<<grid,threads,18944>>>(x,y,a,n,maxrows);
        };
        const int count = n*maxrows;
        const size_t bytes = sizeof(float)*count;
        std::vector<float> ref(count), trial(count);
        CHECK(cudaMemset(a,0xff,bytes));
        CHECK(cudaMemset(b,0xff,bytes));
        launch(0); CHECK(cudaGetLastError());
        launch(1); CHECK(cudaGetLastError());
        CHECK(cudaMemcpy(ref.data(),a,bytes,cudaMemcpyDeviceToHost));
        CHECK(cudaMemcpy(trial.data(),b,bytes,cudaMemcpyDeviceToHost));
        for (int i=0; i<count; ++i) {
            if (!std::isfinite(ref[i]) || std::memcmp(&ref[i],&trial[i],sizeof(float))) {
                printf("Mismatch columns %d index %d\n", n, i);
                return 1;
            }
        }
        printf("parity %d %d\n", n, count);
        for (int r=-4; r<20; ++r) {
            float ms[2];
            for (int j=0; j<2; ++j) {
                const int mode = (r+4+j)%2;
                CHECK(cudaEventRecord(e0));
                launch(mode);
                launch(mode);
                CHECK(cudaGetLastError());
                CHECK(cudaEventRecord(e1));
                CHECK(cudaEventSynchronize(e1));
                CHECK(cudaEventElapsedTime(&ms[mode],e0,e1));
            }
            if (r>=0) printf("timing %d %d %.3f %.3f\n", n, r, ms[0]*500, ms[1]*500);
        }
    }
    puts("complete");
    return 0;
}
