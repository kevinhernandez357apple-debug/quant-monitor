// Working child order side and size are determined from the previous observed close.
// Current minute volume can only reduce the amount filled and cannot submit a new order.
#include <algorithm>
#include <cmath>
#include <cstdint>

extern "C" int simulate(const double* bar, const int n, const double* weight, const double* flow,
                        int day0, int days, double cap, double fee, double drag, int adverse,
                        int native_seconds, double* daily, double* stat) {
    constexpr double precision=1e8;
    constexpr int64_t minimum=1'000'000;
    double cash=10000., units=10000., last_weight=-1., previous_close=0., prev_volume=0.;
    double spent_fee=0.,spent_impact=0.,turnover=0.,max_participation=0.,slippage=0.;
    double active_days=0.,max_held_mark=1.,within_day_dd=0.;
    int64_t held=0, prev_t=-1, entry=0, total_duration=0, pending_since=0;
    int old_day=-1, fills=0, closed=0, skipped_children=0, binding=0, open_signal_orders=0, canceled=0;
    bool pending=false;
    for(int k=0;k<n;++k) {
        const double* b=bar+6*k;
        const auto t=static_cast<int64_t>(b[0]);
        const int d=static_cast<int>(t/86400)-day0;
        if(d<0){prev_t=t;previous_close=b[4];prev_volume=b[5];continue;}
        if(d>=days)break;
        const double opening=b[1], high=b[2], low=b[3], mark=b[4], volume=b[5];
        const double prior_held=held/precision;
        const bool first_bar=d!=old_day;
        if(first_bar) {
            for(int missing=old_day+1;missing<d;++missing){
                if(missing==0 || flow[missing]!=0.)return 1;
                // No prints and no order on a closed day. Carry its last observation.
                std::copy_n(daily+12*(missing-1),12,daily+12*missing);
                active_days+=daily[12*missing+11];
            }
            const double addition=flow[d];
            if(addition>0.) {
                // Unit issuance uses the first actual open of the day before all activity.
                const double before=cash+prior_held*opening*(1.-fee-drag);
                units+=addition/(before/units);cash+=addition;
            }
            if(weight[d]!=last_weight || addition>0.) {
                if(pending)++canceled;
                pending=true; pending_since=t; ++open_signal_orders;last_weight=weight[d];
            }
            old_day=d;
        }
        auto index=[&](double px,int64_t q){return (cash+(q/precision)*px*(1-fee-drag))/units;};
        const auto observe=[&](double price){
            max_held_mark=std::max(max_held_mark,price);
            within_day_dd=std::max(within_day_dd,1.-price/max_held_mark);
        };
        // High then low bound for the long inventory held while the order is working.
        observe(index(opening,held));observe(index(high,held));observe(index(low,held));
        if(pending && previous_close>0. && prev_t==t-native_seconds) {
            const double w=weight[d],ref=previous_close;
            const double gap=w*(cash+prior_held*ref)-prior_held*ref;
            const int side=gap>0?1:-1;
            int64_t ideal=static_cast<int64_t>(std::floor(precision*std::abs(gap)/(ref*(1.+side*w*(fee+drag)))+1e-8));
            if(side<0)ideal=w==0.?held:std::min(held,ideal);
            const int64_t proposed=std::min(ideal,static_cast<int64_t>(std::floor(precision*cap*prev_volume)));
            const int64_t passive_limit=static_cast<int64_t>(std::floor(precision*cap*volume));
            int64_t size=std::min(proposed,passive_limit);
            const double px=adverse?(side>0?high:low):mark;
            if(side>0)size=std::min(size,static_cast<int64_t>(std::floor(precision*cash/(px*(1+fee+drag))+1e-8)));
            if(side<0 && w==0. && held>size && held-size<minimum)size=std::max<int64_t>(0,held-minimum);
            pending=ideal>=minimum && size<ideal;
            if(ideal>=minimum && size<ideal)++binding;
            if(ideal>=minimum && size<minimum)++skipped_children;
            if(size>=minimum){
                const double q=size/precision,notional=q*px;
                turnover+=notional;spent_fee+=fee*notional;spent_impact+=drag*notional;
                slippage+=side*q*(px-ref);
                if(!held)entry=t+native_seconds;
                held+=side*size;
                cash-=side*notional+(fee+drag)*notional;
                ++fills;
                if(cash < -1e-4 || held<0) return 2;
                if(held==0){++closed;total_duration+=t+native_seconds-entry;}
                max_participation=std::max(max_participation,q/volume);
            }
        }
        observe(index(mark,held));
        const bool last=k+1==n || static_cast<int64_t>(bar[6*(k+1)])/86400!=t/86400;
        if(last) {
            const double q=held/precision,nav=cash+q*mark*(1-fee-drag);
            double* out=daily+12*d;
            out[0]=nav/units;out[1]=nav;out[2]=cash;out[3]=q;out[4]=q*mark*(fee+drag);
            out[5]=turnover;out[6]=spent_fee;out[7]=spent_impact;out[8]=slippage;
            out[9]=fills;out[10]=closed;out[11]=q*mark/(cash+q*mark);
            active_days+=out[11];
        }
        prev_t=t;previous_close=mark;prev_volume=volume;
    }
    if(old_day!=days-1)return 3;
    stat[0]=total_duration;stat[1]=max_participation;stat[2]=skipped_children;stat[3]=binding;
    stat[4]=open_signal_orders;stat[5]=canceled;stat[6]=pending;stat[7]=within_day_dd;stat[8]=active_days/days;
    return 0;
}
