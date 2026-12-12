#pragma once
// Eight verification rounds per window. Reset for each new sequence.
struct q4_depth {
    int depth=3, accepted=0, rounds=0;
    bool active=false;
    void feedback(int count) {
        if (!active) return;
        active=false;
        accepted+=count;
        if (++rounds<8) return;
        if (depth==3 && accepted>=21) depth=4;
        else if (depth==4 && accepted<=22) depth=3;
        accepted=rounds=0;
    }
};
