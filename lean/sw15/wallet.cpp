// Spot-only child-order execution on Kraken minute trade bars. Portfolio state is local to one call.
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <deque>
#include <utility>
extern "C" int tier_full(const double *m, const double *slot, const int64_t *starts,
    const double *goals, const double *flow, int a, int b, int firstday, int ndays,
    double initial, double minqty, double cap, double fee, double drag, int adverse,
    double *day, double *stats, double *closedpnl, const double* thresholds, const double* rates, int levels, double* tier_volume, double* trips, int delay, int full_marks, double* log, int log_limit, double* state, double* detail) {
    std::deque<std::pair<int64_t,double>> fills30;
    double rolling=0., maxrolling=0.;int top=0;
    auto tier_at=[&](int64_t t) {
        while(!fills30.empty() && fills30.front().first<t-30LL*86400) {
            rolling-=fills30.front().second;fills30.pop_front();
        }
        int level=int(std::upper_bound(thresholds,thresholds+levels,std::max(0.,rolling))-thresholds)-1;
        fee=rates[level];return level;
    };
    const auto scale=100000000LL;
    const auto lot=std::llround(minqty*scale);
    double cash=initial, units=initial, cost_basis=0, realized=0, fees=0, impact=0, price_gap=0;
    double turnover=0, last_weight=-1, prevnav=initial, cycle_pnl=0, high_unit=1, intradd=0, duration=0, max_part=0;
    int64_t held=0,entry=0;
    int fills=0, closed=0, rejects=0, clipped=0, canceled=0, triggered=0, old_day=-1;
    int64_t decision=0; double close_peak=1., close_dd=0.; int64_t retain=0; double paid=0, proceeds=0, coins=0, maxparticipation=0; int children=0; bool pending=false;
    auto mark=[&](double p){
        const double u=(cash+(held/double(scale))*p*(1.-fee-drag))/units;
        high_unit=std::max(u,high_unit);intradd=std::max(intradd,1.-u/high_unit);
    };
    for(int i=a;i<b;++i){
        const double *s=slot+6*i;
        const int d=static_cast<int>(s[0]/86400)-firstday;
        if(d<0 || d>=ndays) return 1;
        tier_at(int64_t(s[0]));
        double f=0;
        if(d!=old_day) {
            for(int missing=old_day+1;missing<d;++missing) {
                // No venue prints: carry last mark. External capital remains idle until the venue returns.
                if(missing==0 || flow[missing]!=0.)return 2;
                std::copy_n(day+14*(missing-1),14,day+14*missing);
            }
            f=flow[d];units+=f/(prevnav/units);cash+=f;old_day=d;
        }
        double w=goals[i];
        state[3*(i-a)]=cash;state[3*(i-a)+1]=held/double(scale);state[3*(i-a)+2]=pending;
        if(w!=last_weight || f>0){ decision=int64_t(s[0]); if(pending)++canceled; if(w==-0.5){retain=held-held/2; if(held-retain<lot || retain<lot)retain=held;} pending=true;++triggered;last_weight=w; }
        const auto end=starts[i+1];
        auto k=starts[i];
        // Marks over a slot without any order can be bounded in constant time; high-before-low is conservative.
        if(!pending && !full_marks) {mark(s[1]);mark(s[2]);mark(s[3]);mark(s[4]);}
        else for(;k<end;++k){
            const double* u=m+6*k;
            const int64_t ts=static_cast<int64_t>(u[0]);
            mark(u[1]);mark(u[2]);mark(u[3]);
            if(pending && ts>=decision+60LL*delay && k>0 && int64_t(m[6*(k-1)])+60==ts){
                const int level=tier_at(ts+60);
                const double ref=m[6*(k-1)+4], qty=held/double(scale);
                const double gap=w*(cash+qty*ref)-qty*ref; const bool half=(w==-0.5); const int side=half?-1:(gap>0?1:-1);
                auto ideal=half?std::max<int64_t>(0,held-retain):(int64_t)std::floor(std::abs(gap)*scale/(ref*(1.+side*w*(fee+drag)))+1e-8);
                if(side<0)ideal=w==0?held:std::min(held,ideal);
                const auto before=(int64_t)std::floor(cap*m[6*(k-1)+5]*scale);
                const auto after=(int64_t)std::floor(cap*u[5]*scale);
                auto size=std::min({ideal,before,after});
                const double px=adverse?(side>0?u[2]:u[3]):u[4];
                if(side>0)size=std::min(size,(int64_t)std::floor(cash*scale/(px*(1.+fee+drag))+1e-8));
                if(side<0 && w==0 && size<held && held-size<lot)size=std::max<int64_t>(0,held-lot);
                pending=ideal>=lot && ideal/double(scale)*ref>=.5 && size<ideal;
                if(pending)++clipped;
                if(pending && size<lot)++rejects;
                if(size>=lot && size/double(scale)*px>=.5) {
                    const double quantity=size/double(scale), usd=quantity*px, charge=usd*(fee+drag);
                    if(log_limit) {
                        if(fills>=log_limit)return 5;
                        double *r=log+fills*12;
                        r[0]=decision;r[1]=ts+60;r[2]=side;r[3]=quantity;r[4]=px;r[5]=charge;
                        r[6]=fee;r[7]=ref;r[8]=m[6*(k-1)+5];r[9]=u[5];r[10]=cash;r[11]=qty;
                    }
                    if(!held){entry=ts+60;cycle_pnl=0;paid=proceeds=coins=maxparticipation=0;children=0;}
                    if(side>0){paid+=usd+charge;coins+=quantity;}else{proceeds+=usd-charge;}
                    children++;maxparticipation=std::max(maxparticipation,quantity/std::min(u[5],m[6*(k-1)+5]));
                    if(side>0) cost_basis=(cost_basis*qty+usd+charge)/(qty+quantity);
                    else { const double pnl=quantity*(px-cost_basis)-charge;realized+=pnl;cycle_pnl+=pnl; }
                    held+=side*size;cash-=side*usd+charge;fees+=usd*fee;impact+=usd*drag;
                    price_gap+=side*quantity*(px-ref);turnover+=usd;max_part=std::max(max_part,quantity/u[5]);
                    tier_volume[level]+=usd;maxrolling=std::max(maxrolling,rolling);top=std::max(top,level);
                    fills30.emplace_back(ts+60,usd);rolling+=usd;
                    ++fills;
                    if(held==0){double *rec=trips+7*closed;rec[0]=entry;rec[1]=ts+60;rec[2]=paid;rec[3]=proceeds;rec[4]=coins;rec[5]=children;rec[6]=maxparticipation; closedpnl[closed++]=cycle_pnl;duration+=ts+60-entry;cost_basis=0;}
                    if(cash<-.0001 || held<0)return 3;
                }
            }
            mark(u[4]);
            if(full_marks){
                const double v=(cash+(held/double(scale))*u[4]*(1.-fee-drag))/units;
                close_peak=std::max(close_peak,v);close_dd=std::max(close_dd,1.-v/close_peak);
            }
            if(!full_marks && !pending && k+1<end){
                // Remaining high/low may also include earlier minutes of this slot. Taking an envelope gives an upper bound only.
                mark(s[2]);mark(s[3]);mark(s[4]);break;
            }
        }
        if(i+1==b || static_cast<int>(slot[6*(i+1)]/86400)-firstday!=d){
            tier_at(int64_t(m[6*(end-1)])+60);
            const double q=held/double(scale), px=s[4], unreal=q*(px*(1-fee-drag)-cost_basis);
            const double nav=cash+q*px*(1-fee-drag);prevnav=nav;
            auto out=day+d*14;
            out[0]=nav;out[1]=nav/units;out[2]=cash;out[3]=q;out[4]=realized;out[5]=unreal;
            out[6]=q*px/(cash+q*px);out[7]=fees;out[8]=impact;out[9]=price_gap;out[10]=fills;
            out[11]=q*px*(fee+drag);out[12]=intradd;out[13]=turnover;
        }
    }
    if(old_day!=ndays-1)return 4;
    detail[0]=close_dd; stats[0]=closed;stats[1]=fills;stats[2]=duration;stats[3]=clipped;stats[4]=rejects;
    stats[5]=max_part;stats[6]=canceled;stats[7]=triggered;stats[8]=pending;stats[9]=turnover;
    stats[10]=maxrolling;stats[11]=top;return 0;
}
