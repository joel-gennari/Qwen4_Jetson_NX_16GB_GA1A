    // Keep both controls in the replay. Freeze one challenger per shape beforehand.
    void time_dense(int pass, int * selected) {
        cudaEvent_t first, last;
        CHECK(cudaEventCreate(&first)); CHECK(cudaEventCreate(&last));
        for (int n = 4; n >= 2; --n) {
            int order[modes] = {0,1,2,3,4,5,6,7,8};
            const int limit = pass ? 3 : modes;
            if (pass) order[2] = selected[n];
            int ns[modes][18];
            for (int r = -limit; r < 18; ++r) {
                for (int j = 0; j < limit; ++j) {
                    const int m = order[(j+r+limit)%limit];
                    CHECK(cudaEventRecord(first));
                    for (int k = 0; k < 8; ++k) launch(m,n,routes,width);
                    CHECK(cudaGetLastError());
                    CHECK(cudaEventRecord(last)); CHECK(cudaEventSynchronize(last));
                    float ms;
                    CHECK(cudaEventElapsedTime(&ms,first,last));
                    if (r >= 0) ns[m][r] = int(ms*125000.f+0.5f);
                }
                if (r >= 0) {
                    printf("timing %s %d %d",label,n,r);
                    for (int j=0; j<limit; ++j) printf(" %d",ns[order[j]][r]);
                    puts("");
                }
            }
            if (!pass) {
                int best = 0;
                for (int m=2; m<modes; ++m) {
                    std::sort(ns[m], ns[m]+18);
                    const int elapsed = ns[m][8] + ns[m][9];
                    if (m == 2 || elapsed < best) {
                        best = elapsed;
                        selected[n] = m;
                    }
                }
                printf("selected %s %d %d\n",label,n,selected[n]);
            }
        }
        CHECK(cudaEventDestroy(first)); CHECK(cudaEventDestroy(last));
    }
};

int main() {
    int xs_choice[5] = {}, s_choice[5] = {};
    for (int pass=0; pass<2; ++pass) {
        printf("pass %d\n",pass);
        std::mt19937 rng(pass ? 131413 : 131212);
        Fixture<GGML_TYPE_IQ2_XS,block_iq2_xs> xs("xs",rng);
        Fixture<GGML_TYPE_IQ2_S,block_iq2_s> s("s",rng);
        xs.parity(pass ? 7 : 13); s.parity(pass ? 7 : 13);
        xs.time_dense(pass,xs_choice); s.time_dense(pass,s_choice);
    }
    puts("complete");
}
