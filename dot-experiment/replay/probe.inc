
#include <random>
#include <vector>
#include <cmath>
#include <cstdio>
#include <cstring>

#define CHECK(call) do { cudaError_t e_=(call); if(e_!=cudaSuccess) { \
    fprintf(stderr,"CUDA line %d %s\n", __LINE__, cudaGetErrorString(e_)); return 1; } } while(0)

int main() {
    constexpr int H=32, HK=16, D=128, N=4, V=D*H, Q=D*HK, S=D*V;
    constexpr int inputs=S+4*N*Q+2*N*V+4*N*H+2*H;
    constexpr int outputs=S+2*N*V+N*Q+2*N*H;
    std::mt19937 rng(121211);
    std::uniform_real_distribution<float> dist(-0.25f,0.25f);
    std::vector<float> host(inputs);
    for(auto & value:host) value=dist(rng);
    float *src,*out;
    int *replayed;
    CHECK(cudaMalloc(&src,inputs*sizeof(float)));
    CHECK(cudaMalloc(&out,outputs*sizeof(float)));
    CHECK(cudaMalloc(&replayed,sizeof(int)));
    CHECK(cudaMemcpy(src,host.data(),inputs*sizeof(float),cudaMemcpyHostToDevice));
    const float *q=src+S,*k=q+N*Q,*v=k+N*Q,*g=v+N*V,*b=g+N*H;
    gdn_replay_args rep{};
    rep.pk=b+N*H; rep.pv=rep.pk+N*Q; rep.pgb=rep.pv+N*V;
    rep.dt=rep.pgb+2*N*H; rep.a=rep.dt+H;
    rep.sk1=rep.sv1=D; rep.sg1=1; rep.sk2=Q; rep.sv2=V; rep.sg2=H;
    rep.n_rep=replayed; rep.n_pend=N; rep.eps=1e-6f; rep.qk_scale=0.08838835f;
    rep.st[0]=out+S+N*V; rep.st[1]=rep.st[0]+N*Q;
    rep.st[2]=rep.st[1]+N*V; rep.st[3]=rep.st[2]+N*H;
    rep.st2[0]=Q; rep.st2[1]=V; rep.st2[2]=rep.st2[3]=H;
    const dim3 block(32,4), grid(H,1,8), adjacent(8,1,H);
    auto launch=[&](int mode,int n) {
#define RUN(fn,shape) fn<128,false,false,true,4,true><<<shape,block>>>( \
        q,k,v,g,b,src,out+S,out,H,n,1,D,Q,N*Q,D,V,N*V,1,H,N*H, \
        init_fastdiv_values(HK),init_fastdiv_values(1),rep.qk_scale,S,1,rep)
        if(mode==0) RUN(gated_delta_net_cuda,grid);
        else if(mode==1) RUN(by_head,adjacent);
        else RUN(five_blocks,grid);
#undef RUN
    };
    cudaFuncAttributes attr{};
#define STATS(fn) do { CHECK((cudaFuncGetAttributes(&attr,fn<128,false,false,true,4,true>))); \
    printf("kernel %s registers %d local_bytes %zu\n",#fn,attr.numRegs,attr.localSizeBytes); } while(0)
    STATS(gated_delta_net_cuda);
    STATS(by_head);
    STATS(five_blocks);
    std::vector<float> actual(outputs),ref(outputs);
    for(int n=1;n<=N;++n) for(int r=0;r<=N;++r) for(int keep=0;keep<2;++keep) {
        rep.keep=keep;
        CHECK(cudaMemcpy(replayed,&r,sizeof(int),cudaMemcpyHostToDevice));
        for(int mode=0;mode<3;++mode) {
            CHECK(cudaMemset(out,0xff,outputs*sizeof(float)));
            launch(mode,n);
            CHECK(cudaGetLastError());
            CHECK(cudaMemcpy(actual.data(),out,outputs*sizeof(float),cudaMemcpyDeviceToHost));
            if(mode==0) ref=actual;
            if(memcmp(ref.data(),actual.data(),outputs*sizeof(float))) return 2;
            auto finite=[&](float *p,int len) {
                for(int i=0;i<len;++i) if(!std::isfinite(actual[p-out+i])) return false;
                return true;
            };
            if(!finite(out,S+n*V)) return 3;
            for(int j=0;j<4;j++) if(!finite(rep.st[j],n*rep.st2[j])) return 4;
        }
    }
    puts("parity 40 OK");
    cudaEvent_t a,btime;
    CHECK(cudaEventCreate(&a)); CHECK(cudaEventCreate(&btime));
    for(int r:{0,2,4}) {
        rep.keep=true;
        CHECK(cudaMemcpy(replayed,&r,sizeof(int),cudaMemcpyHostToDevice));
        for(int i=-3;i<18;++i) {
            float us[3];
            for(int j=0;j<3;++j) {
                const int m=(j+i+3)%3;
                CHECK(cudaEventRecord(a));
                for(int t=0;t<32;++t) launch(m,N);
                CHECK(cudaEventRecord(btime)); CHECK(cudaEventSynchronize(btime));
                CHECK(cudaEventElapsedTime(&us[m],a,btime));
                us[m]*=1000.f/32;
            }
            if(i>=0) printf("%d %d %.3f %.3f %.3f\n",r,i,us[0],us[1],us[2]);
        }
    }
    puts("complete");
    return 0;
}
