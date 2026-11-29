// Replay existing spot M1 OHLCVT. Every proposed child uses lagged price and volume.
#include <algorithm>
#include <cmath>
#include <cstdint>
extern "C" int account(const double* bars,int n,const int* signals,const double* flows,int start,int length,
                       int enter,int leave,int is_pac,int delay,double cap,double commission,double impact,
                       double initial,long long minimum,double* daily,double* stats,double* closed){
    constexpr double scale=1e8;
    const double cost=commission+impact;
    double cash=initial,units=initial,previous_px=0,previous_volume=0,trade_spend=0,turn=0,spent_fee=0,drag=0;
    double max_part=0,peak=1,maxdraw=0,exposure=0,basis=0,realized=0; long long held=0,quantity=0,prev_t=-1;
    int fills=0,settled=0,short_signal=0,gaps=0,cap_hits=0,old=-1,active=0,denials=0,partial=0,delayed_days=0;
    bool armed=false,exiting=false;int prior_buy_day=-1;
    for(int i=0;i<n;++i){
        const double* b=bars+i*6;long long t=(long long)b[0];int d=(int)(t/86400)-start;
        if(d<0){prev_t=t;previous_px=b[4];previous_volume=b[5];continue;}
        if(d>=length)break;
        if(d!=old){
            if(d!=old+1)return 1;
            if(flows[d]){units+=flows[d]*units/(cash+held/scale*b[1]*(1-cost));cash+=flows[d];}
            if(is_pac){if(d==0||flows[d])armed=true;}
            else{
                quantity=0;armed=false;
                if(exiting && held)++delayed_days;
                if(signals[d]<0)++short_signal;
                if(signals[d]>0 && !exiting)armed=true;
            }
            old=d;
        }
        auto observe=[&](double mark){double ix=(cash+held/scale*mark*(1-cost))/units;
            if(ix>peak)peak=ix;if(ix>0)maxdraw=std::max(maxdraw,1.-ix/peak);};
        if(held){
            observe(b[2]);observe(b[3]);
            double prev_gross=cash+held/scale*previous_px;
            if(prev_gross>0)exposure+=(double)(t-prev_t)*(held/scale*previous_px/prev_gross);
        }
        const int minute=(t%86400)/60;
        if(!is_pac && minute>=leave+delay && held){exiting=true;armed=false;quantity=0;}
        if(!is_pac && minute>=enter+delay+5){armed=false;quantity=0;}
        const bool may_buy=is_pac ? minute>=delay : minute>=enter+delay;
        if(prev_t==t-60 && (exiting||(armed&&may_buy))){
            bool buy=!exiting;
            if(buy && !quantity){
                if(is_pac || prior_buy_day!=d){
                    double budget=is_pac?cash:.5*cash;
                    quantity=(long long)std::floor(scale*budget/(previous_px*(1+cost)));
                    prior_buy_day=d;
                }
            }
            long long wanted=buy?quantity:held;
            long long before=(long long)std::floor(scale*cap*previous_volume),after=(long long)std::floor(scale*cap*b[5]);
            long long size=std::min({wanted,before,after});
            if(buy)size=std::min(size,(long long)std::floor(scale*cash/(b[4]*(1+cost))));
            if(!buy&&size<held&&held-size<minimum)size=std::max((long long)0,held-minimum);
            if(size<wanted && wanted>=minimum)++cap_hits;
            if(size>=minimum){
                double q=size/scale,notional=q*b[4],paid=notional*cost;
                max_part=std::max(max_part,q/b[5]);if(size<wanted)++partial;
                if(buy){
                    if(!held)trade_spend=0;
                    cash-=notional+paid;held+=size;basis+=notional+paid;
                    trade_spend-=notional+paid;quantity-=size;
                }else{
                    double released=basis*size/held;
                    realized+=notional-paid-released;basis-=released;
                    cash+=notional-paid;held-=size;trade_spend+=notional-paid;
                    if(!held){closed[settled++]=trade_spend;basis=0;exiting=false;}
                }
                turn+=notional;spent_fee+=commission*notional;drag+=impact*notional;++fills;
            }else if(wanted>=minimum){++denials;}
            if(buy && quantity<minimum){armed=false;quantity=0;}
            if(cash<-.0001 || held<0)return 2;
        }else if(prev_t!=t-60 && (exiting||(armed&&may_buy)))++gaps;
        observe(b[4]);
        bool last=i+1==n || (long long)bars[(i+1)*6]/86400!=t/86400;
        if(last){
            double nav=cash+held/scale*b[4]*(1-cost);
            double* out=daily+6*d;
            out[0]=nav;out[1]=nav/units;out[2]=cash;out[3]=held/scale;out[4]=held/scale*b[4];out[5]=basis;
        }
        prev_t=t;previous_px=b[4];previous_volume=b[5];
    }
    if(old!=length-1)return 3;
    double values[]={turn,spent_fee,drag,(double)fills,(double)settled,maxdraw,
        exposure/(86400*length),(double)short_signal,(double)gaps,(double)cap_hits,max_part,
        realized,(double)denials,(double)partial,(double)delayed_days};
    std::copy(values,values+15,stats);return 0;
}
