#include "compact.hpp"
#include <cstdio>
#include <random>
#include <stdexcept>
using Data = std::vector<llama_token_data>;
static void require(bool ok) { if (!ok) throw std::runtime_error("parity failed"); }
int main() {
    std::mt19937 rng(5704);
    common_params_sampling p;
    p.temp=0;
    require(qwen4_compact::eligible(p));
    p.penalty_freq=1;
    require(!qwen4_compact::eligible(p));
    p.penalty_freq=0;
    p.samplers.pop_back();
    require(!qwen4_compact::eligible(p));
    std::normal_distribution<float> normal(0,4);
    int passed=0;
    for (int k: {1,20,40,128}) for (int suppressed: {0,3,64}) for (float amount: {0.0f,1.5f,2.0f}) {
        for (int variant=0; variant<4; ++variant) {
            int n=variant==0?248320:65549;
            std::vector<float> x(n);
            for (int i=0;i<n;++i) {
                float val=normal(rng);
                if (variant==1) val=std::round(val);
                if (variant==2 && i>=2048) val=-500;
                if (variant==3 && i<2048) val=1000-i;
                x[i]=val;
            }
            if (variant==3) x[n-1]=1001-k-suppressed-amount;
            Data full(n), narrow;
            for (int i=0;i<n;++i) full[i]={i,x[i],0};
            bool used=qwen4_compact::collect(x.data(),n,k,suppressed,amount,narrow);
            if (!used) { require(variant==1 || k>=40 || suppressed>=3); continue; }
            auto top = [&](Data & data) {
                for (auto & t:data) {
                    if (t.id<suppressed) t.logit=-INFINITY;
                    if (t.id<2048 || t.id%7==0) t.logit-=amount;
                }
                std::partial_sort(data.begin(),data.begin()+k,data.end(),
                    [](auto & a,auto & b){return a.logit>b.logit;});
            };
            top(full); top(narrow);
            for(int i=0;i<k;++i) require(full[i].id==narrow[i].id && full[i].logit==narrow[i].logit);
            ++passed;
        }
    }
    Data out;
    std::vector<float> flat(65536);
    require(!qwen4_compact::collect(flat.data(),flat.size(),20,0,1.5f,out));
    require(!qwen4_compact::collect(flat.data(),flat.size(),0,0,1.5f,out));
    require(!qwen4_compact::collect(flat.data(),flat.size(),20,65,1.5f,out));
    require(passed>=90);
    printf("%d exact top-k comparisons, %d dense fallbacks, parameter and flat-input guards passed\n",passed,144-passed);
}
