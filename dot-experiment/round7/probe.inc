template<ggml_type type, class X, bool up>
void trial(const char * label, std::mt19937 &rng){
    constexpr int rows=up?512:2048, cols=up?2048:512, steps=cols/256;
    constexpr int count=rows*4*routes, gap=routes+1;
    std::vector<X> vx(bank*2);
    for(X &x:vx){
        for(auto *p=(unsigned char *)&x;p<(unsigned char *)(&x+1);++p)*p=rng()&255;
        x.d=__float2half(0.00005f*(1+rng()%12));
    }
    std::vector<block_q8_1> vy(1024);
    for(auto &q:vy){
        q.ds=__halves2half2(__float2half(0.001f),__float2half(0.f));
        for(auto &a:q.qs)a=int(rng()&255)-128;
    }
    X *x=allocate<X>(vx.size(),vx.data());
    auto *y=allocate<block_q8_1>(vy.size(),vy.data());
    int iv[gap*4]; for(int j=0;j<gap*4;j++) iv[j]=j*13%32;
    int *ids=allocate(gap*4,iv);
    float *a=allocate<float>(count),*b=allocate<float>(count);
    ggml_cuda_mm_fusion_args_device fusion{};
    fusion.gate=x+bank;fusion.glu_op=GGML_GLU_OP_SWIGLU;
    auto run=[&](auto which,int n,int stride,int ystride){
        constexpr int m=decltype(which)::value;
        dim3 grid(rows/2,routes), nt(32,n);
        if constexpr(up){
            mul_mat_vec_q_moe<type,2,true,m><<<grid,nt>>>(x,y,ids,fusion,m?b:a,cols,make_uint3(1,0,1),rows,
                steps,ystride,rows*routes,rows*steps,cols/32,rows,n,stride);
        } else if constexpr(m){
            t7_down<type,m==2><<<grid,nt>>>(x,y,ids,b,steps,ystride,rows*routes,rows*steps,cols/32,rows,stride);
        } else {
            t6_down<type><<<grid,nt>>>(x,y,ids,a,steps,ystride,rows*routes,rows*steps,cols/32,rows,stride);
        }
    };
    auto launch=[&](int m,int n,int stride,int ystride){
        if(m==0)run(std::integral_constant<int,0>{},n,stride,ystride);
        if(m==1)run(std::integral_constant<int,1>{},n,stride,ystride);
        if(m==2)run(std::integral_constant<int,2>{},n,stride,ystride);
    };
    constexpr int width=up?64:128;
    std::vector<float> ref(count),now(count);
    int checked=0;
    for(int n=4;n>=2;n--){
        if(n!=4){
            for(int i=0;i<gap*4;i++)iv[i]=i%7==0?-1:i%11;
            CHECK(cudaMemcpy(ids,iv,sizeof(iv),cudaMemcpyHostToDevice));
        }
        const int size=n*rows*routes;
        for(int mode=0;mode<=2;mode++){
            CHECK(cudaMemset(mode?b:a,0xff,size*sizeof(float)));
            launch(mode,n,n==4?routes:gap,n==4?width:width*2);
            CHECK(cudaGetLastError());
            CHECK(cudaMemcpy(mode?now.data():ref.data(),mode?b:a,size*sizeof(float),cudaMemcpyDeviceToHost));
            if(mode){
                for(int j=0;j<size;j++)if(!std::isfinite(ref[j])||std::memcmp(&ref[j], &now[j],sizeof(float))){
                    printf("Mismatch %s n=%d mode=%d j=%d\n",label,n,mode,j);
                    std::exit(1);
                }
                checked+=size;
            }
        }
    }
    printf("%s 0/%d differing or nonfinite\n",label,checked);
    for(int j=0;j<gap*4;j++)iv[j]=j*13%32;
    CHECK(cudaMemcpy(ids,iv,sizeof(iv),cudaMemcpyHostToDevice));
    cudaEvent_t first,last;CHECK(cudaEventCreate(&first)); CHECK(cudaEventCreate(&last));
    for(int i=0;i<15;i++){
        float us[3];
        for(int j=0;j<3;j++){
            int mode=(j+i)%3;
            CHECK(cudaEventRecord(first));
            for(int k=0;k<8;k++)launch(mode,4,routes,width);
            CHECK(cudaEventRecord(last));CHECK(cudaEventSynchronize(last));
            float ms; CHECK(cudaEventElapsedTime(&ms,first,last));
            us[mode]=ms*125;
        }
        if(i>=3)printf("%s %.3f %.3f %.3f\n",label,us[0],us[1],us[2]);
    }
    CHECK(cudaEventDestroy(first));CHECK(cudaEventDestroy(last));
    CHECK(cudaFree(x));CHECK(cudaFree(y));CHECK(cudaFree(ids));CHECK(cudaFree(a));CHECK(cudaFree(b));
}
int main(){
    std::mt19937 rng(121227);
    trial<GGML_TYPE_IQ2_XXS,block_iq2_xxs,true>("gate",rng);
    trial<GGML_TYPE_IQ2_XXS,block_iq2_xxs,false>("xxs",rng);
    trial<GGML_TYPE_IQ2_XS,block_iq2_xs,false>("xs",rng);
    trial<GGML_TYPE_IQ2_S,block_iq2_s,false>("s",rng);
    puts("complete");
}
