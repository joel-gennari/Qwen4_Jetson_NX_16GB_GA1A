        attributes(0,t7_down<type,false>);
        attributes(1,grouped_down<type,1>);
        attributes(2,tile_down<type,2,false>);
        attributes(3,tile_down<type,3,false>);
        attributes(4,tile_down<type,4,false>);
        attributes(5,tile_down<type,5,false>);
        attributes(6,tile_down<type,6,false>);
        attributes(7,tile_down<type,2,true>);
        attributes(8,tile_down<type,4,true>);
// Launch
    static constexpr int modes = 9;
    template<int group, bool interleave>
    void tile(int n, int stride, int ystride) {
        const dim3 nt(32,group,interleave ? n : 1);
        const dim3 grid((rows/2 + group-1)/group,routes,interleave ? 1 : n);
        tile_down<type,group,interleave><<<grid,nt>>>(
            x,y,ids,b,steps,ystride,rows*routes,rows*steps,cols/QK8_1,rows,stride);
    }

    void launch(int m, int n, int stride, int ystride) {
        switch (m) {
            case 0:
                t7_down<type,false><<<dim3(rows/2,routes),dim3(32,n)>>>(
                    x,y,ids,a,steps,ystride,rows*routes,rows*steps,cols/QK8_1,rows,stride);
                break;
            case 1:
                grouped_down<type,1><<<dim3(rows/16,routes,n),dim3(32,8)>>>(
                    x,y,ids,b,steps,ystride,rows*routes,rows*steps,cols/QK8_1,rows,stride);
                break;
            case 2: tile<2,false>(n,stride,ystride); break;
            case 3: tile<3,false>(n,stride,ystride); break;
            case 4: tile<4,false>(n,stride,ystride); break;
            case 5: tile<5,false>(n,stride,ystride); break;
            case 6: tile<6,false>(n,stride,ystride); break;
            case 7: tile<2,true>(n,stride,ystride); break;
            case 8: tile<4,true>(n,stride,ystride); break;
        }
    }
