#include "depth.hpp"
#include <cassert>
int main() {
    q4_depth d;
    auto window=[&](int n) {
        for(int i=0;i<8;i++) {
            d.active=true;
            d.feedback(n/8+(i<n%8));
            d.feedback(0);
        }
        assert(d.rounds==0);
    };
    window(20); assert(d.depth==3);
    window(21); assert(d.depth==4);
    window(23); assert(d.depth==4);
    window(22); assert(d.depth==3);
    window(24); assert(d.depth==4);
    d={}; assert(d.depth==3 && d.rounds==0);
}
