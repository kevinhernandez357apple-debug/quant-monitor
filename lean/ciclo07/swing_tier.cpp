// Independent D1 child-order ledger; the fee tier is computed using earlier fills only.
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <deque>
#include <utility>

extern "C" int tier(const double *m, const int64_t *cuts, const double *target,
    const double *flows, int n, double initial, double minimum, double cap, double drag,
    int adverse, const double* thresholds, const double* rates, int levels,
    double* daily, double* totals, double* level_vol) {
    const int64_t scale=100000000,lot=llround(minimum*scale);
    int64_t held=0;std::deque<std::pair<int64_t,double>> tape;
    double cash=initial,units=initial,basis=0,realized=0,fee_paid=0,impact=0,rolling=0,peak_roll=0,prev=initial;
    double prior=-1,prior_mark=0,volume=0;
    int fills=0,max_tier=0;bool pending=false;
    auto fee_tier=[&](int64_t end){
        while(!tape.empty() && tape.front().first<end-30LL*86400){
            rolling-=tape.front().second;tape.pop_front();
        }
        return int(std::upper_bound(thresholds,thresholds+levels,std::max(0.,rolling))-thresholds)-1;
    };
    for(int d=0;d<n;++d) {
        const auto first=cuts[d],end=cuts[d+1];
        const double goal=target[d];
        units+=flows[d]/(prev/units);cash+=flows[d];
        if(goal!=prior || flows[d]>0){pending=true;prior=goal;}
        for(auto i=first;i<end && pending;++i){
            const double* bar=m+6*i;
            if(i==0)continue;
            const double* last=bar-6;
            const int64_t time=int64_t(bar[0])+60;
            if(last[0]+60!=bar[0])continue;
            // Prior prints ending exactly at the start of this minute are available.
            const int level=fee_tier(time);
            const double fee=rates[level],q=held/double(scale),ref=last[4];
            const double gap=goal*(cash+q*ref)-q*ref;
            int sign=gap>0?1:-1;
            const double px=adverse?(sign>0?bar[2]:bar[3]):bar[4];
            auto want=(int64_t)floor(fabs(gap)*scale/(ref*(1.+sign*goal*(fee+drag)))+1e-8);
            if(sign<0)want=goal==0?held:std::min(held,want);
            auto size=std::min({want,(int64_t)floor(cap*last[5]*scale),(int64_t)floor(cap*bar[5]*scale)});
            if(sign>0)size=std::min(size,(int64_t)floor(cash*scale/(px*(1.+fee+drag))+1e-8));
            if(sign<0 && goal==0 && size<held && held-size<lot)size=std::max<int64_t>(0,held-lot);
            pending=want>=lot && want/double(scale)*ref>=.5 && size<want;
            if(size>=lot && size/double(scale)*px>=.5){
                const double amt=size/double(scale),usd=amt*px,charge=usd*(fee+drag);
                if(sign>0)basis=(basis*q+usd+charge)/(q+amt);
                else realized+=amt*(px-basis)-charge;
                cash-=sign*usd+charge;held+=sign*size;fee_paid+=usd*fee;impact+=usd*drag;
                if(held==0)basis=0.;
                if(cash<-.0001 || held<0)return 1;
                volume+=usd;peak_roll=std::max(peak_roll,rolling);
                tape.emplace_back(time,usd);rolling+=usd;
                ++fills;level_vol[level]+=usd;max_tier=std::max(level,max_tier);
            }
        }
        if(first!=end)prior_mark=m[6*(end-1)+4];
        if(prior_mark<=0)return 2;
        const int next_level=fee_tier(first!=end?int64_t(m[6*(end-1)])+60:int64_t(m[6*first])-60);
        const double q=held/double(scale),reserve=q*prior_mark*(rates[next_level]+drag);
        const double nav=cash+q*prior_mark-reserve;
        auto out=daily+8*d;
        out[0]=nav;out[1]=nav/units;out[2]=cash;out[3]=q;out[4]=realized;out[5]=q*(prior_mark-basis)-reserve;
        out[6]=fee_paid;out[7]=reserve;prev=nav;
    }
    totals[0]=fills;totals[1]=fee_paid;totals[2]=impact;totals[3]=volume;totals[4]=peak_roll;totals[5]=max_tier;
    return 0;
}
