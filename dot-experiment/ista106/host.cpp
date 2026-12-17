// Run the candidate one lane at a time. Capture the values before warp
// reduction and compare them with direct eight-byte scalar dot products.
// Scale conversion and warp communication are emulated, not GPU timings.
#include <cassert>
#include <cstdint>
#include <cstring>
#include <random>
#include <vector>
#define __device__
#define __global__
#define __shared__
#define __launch_bounds__(a,b)
struct coord {unsigned x,y;} threadIdx, blockIdx;
constexpr int QK8_0=32, QK8_1=32;
struct block_q8_0 {uint16_t d; int8_t qs[32];};
struct block_q8_1 {uint32_t ds; int8_t qs[32];};
static float partial[20];
static bool first[20];
static int count;
template<int width, bool single=false>
static float warp_reduce_sum(float value) {
    static_assert(width == 32);
    assert(count < 20);
    first[count] = single;
    partial[count++] = value;
    return value;
}
static float __half2float(uint16_t v) {
    const float mag = (v&32767)*0.00003125f;
    return (v&32768) ? -mag : mag;
}
static float __low2float(uint32_t v) {return __half2float(uint16_t(v));}
static float __fadd_rn(float x, float y) {return x+y;}
static uint32_t __funnelshift_rc(uint32_t a,uint32_t b,int shift) {
    return ((uint64_t(b)<<32)|a)>>shift;
}
static int get_int_b2(const int8_t * p,int word) {
    int result;
    std::memcpy(&result,p+4*word,4);
    return result;
}
static int get_int_b4(const int8_t * p,int word) {return get_int_b2(p,word);}
static int ggml_cuda_dp4a(int a,int b,int sum) {
    for (int i=0; i<32; i+=8) sum += int8_t(uint32_t(a)>>i)*int8_t(uint32_t(b)>>i);
    return sum;
}
static void ggml_cuda_pdl_sync() {}
static void ggml_cuda_pdl_lc() {}
static void complete(uint32_t * scratch,const block_q8_1 * y,int sy,int tid,int threads) {
    for (int i=0; i<360; ++i) {
        uint32_t value;
        std::memcpy(&value,reinterpret_cast<const char *>(y+(i/72)*sy)+4*(i%72),4);
        if (i%threads == tid) assert(scratch[i] == value);
        else scratch[i] = value; // stand in for the other threads
    }
}
#define __syncthreads() complete(scratch,y,sy,warp*32+lane,warps*32)
#include "dense106.cuh"

template<int warps,int resident,int tile,bool aligned,bool stage>
static void test(int sx, int sy, int sd) {
    std::mt19937 rng(106091);
    std::vector<block_q8_0> x(8192*sx);
    std::vector<block_q8_1> y(5*sy);
    std::vector<float> out(5*sd,1000000.f);
    for (auto & w : x) {
        w.d = rng();
        for (auto & b : w.qs) b = rng();
    }
    for (auto & a : y) {
        a.ds = rng();
        for (auto & b : a.qs) b = rng();
    }
    for (int k=0;k<8;++k) {
        x[k].d=0x8000;
        x[sx+k].d=0;
    }
    for (int cta : {0, 1, 8192/(warps*tile)-1}) {
        blockIdx.x = cta;
        for (int w=0;w<warps;++w) for (int lane=0;lane<32;++lane) {
            threadIdx.x=lane;
            threadIdx.y=w;
            count=0;
            dense106<warps,resident,tile,aligned,stage>(x.data(),y.data(),out.data(),sx,sy,sd);
            assert(count == 5*tile);
            for (int i=0;i<tile;++i) for (int j=0;j<5;++j) {
                const int row=(cta*warps+w)*tile+i;
                const auto & weight=x[row*sx+lane/4];
                const auto & act=y[j*sy+lane/4];
                int sum=0;
                for (int k=8*(lane%4); k<8*(lane%4+1); ++k) sum += weight.qs[k]*act.qs[k];
                const float ref=0.f+(__half2float(weight.d)*__low2float(act.ds))*float(sum);
                assert(!std::memcmp(&ref,&partial[i*5+j],sizeof(float)));
                assert(first[i*5+j] == !(row&1));
                auto & stored=out[j*sd+row];
                if (lane == (row&1)) {
                    assert(!std::memcmp(&ref,&stored,sizeof(float)));
                    stored=1000000.f;
                } else assert(stored == 1000000.f);
            }
        }
    }
}
