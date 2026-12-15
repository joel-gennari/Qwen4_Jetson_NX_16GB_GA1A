    cudaStream_t stream;
    CHECK(cudaStreamCreateWithFlags(&stream,cudaStreamNonBlocking));
    auto launch = [&](int mode,int stride,int sy) {
        if (!mode) {
            if constexpr (type==GGML_TYPE_IQ2_XS) {
                pair_routes<<<1,64,0,stream>>>(ids,stride,plan);
                reuse_down<type,4><<<dim3(rows/8,40),dim3(32,4),0,stream>>>(
                    x,y,ids,plan,a,steps,sy,rows*routes,rows*steps,cols/32,rows,stride);
            } else if constexpr (type==GGML_TYPE_IQ2_S) {
                t7_down_five<type,false><<<dim3(rows/2,routes),dim3(32,tokens),0,stream>>>(
                    x,y,ids,a,steps,sy,rows*routes,rows*steps,cols/32,rows,stride);
            } else {
                t6_down<type><<<dim3(rows/2,routes),dim3(32,tokens),0,stream>>>(
                    x,y,ids,a,steps,sy,rows*routes,rows*steps,cols/32,rows,stride);
            }
            return;
        }
        pair_routes<<<1,64,0,stream>>>(ids,stride,plan);
// MODES
    };
