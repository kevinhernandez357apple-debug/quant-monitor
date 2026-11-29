#include <algorithm>
#include <cmath>
#include <cstdint>
#include <limits>

struct Tick {int64_t t; int32_t bid,ask;};
constexpr int64_t M15=900000;
constexpr double S=100000.;
extern "C" int bars(const Tick* q,int n,double* data,int maximum){
    int slots=0;int64_t previous=-1;double *r=nullptr;
    for(int i=0;i<n;++i){
        const int64_t t=q[i].t, current=t/M15*M15;
        const double b=q[i].bid/S,a=q[i].ask/S,m=(b+a)/2,half=(a-b)/2;
        if(current!=previous){
            if(slots>=maximum)return -1;
            r=data+15*slots++;
            r[0]=current;r[1]=r[2]=t;r[3]=r[4]=r[5]=r[6]=m;
            r[7]=b;r[8]=a;r[9]=b;r[10]=a;r[11]=b;r[12]=a;r[13]=0;r[14]=0;previous=current;
        }
        r[2]=t;r[4]=std::max(r[4],m);r[5]=std::min(r[5],m);r[6]=m;r[9]=b;r[10]=a;
        r[11]=std::min(r[11],b);r[12]=std::max(r[12],a);r[13]+=1;r[14]+=half;
    }
    return slots;
}
const Tick* lower(const Tick* q,const Tick* end,int64_t t){
    return std::lower_bound(q,end,t,[](const Tick& a,int64_t b){return a.t<b;});
}
extern "C" void replay(const Tick* q,int n,const double* signals,int count,double slip,int lag,double* out){
    const Tick* end=q+n;
    for(int i=0;i<count;++i){
        const auto* s=signals+3*i;auto r=out+16*i;
        std::fill(r,r+16,std::numeric_limits<double>::quiet_NaN());
        int sign=(int)s[1];const int64_t tim=(int64_t)s[0],wanted=tim+lag;
        const Tick* at=lower(q,end,wanted);
        if(at==end||at->t>wanted+30000){r[0]=0;continue;}
        const double ep=(sign>0?at->ask:at->bid)/S+sign*slip,R=s[2]*1.5;
        const int64_t deadline=at->t+4*3600000;
        double best=0.,worst=0.;int reason=0;int64_t trigger=deadline;
        const Tick* pos=at+1;
        for(;pos<end && pos->t<deadline;++pos){
            double px=(sign>0?pos->bid:pos->ask)/S;
            const double delta=sign*(px-ep);
            if(delta<=-R||delta>=2*R){reason=delta<0?-1:1;trigger=pos->t;break;}
        }
        const Tick* final=lower(pos,end,trigger+lag);
        if(final==end){r[0]=-1;continue;}
        int64_t maxgap=0,prev=at->t;
        for(const Tick* k=at;k<=final;++k){
            const double mark=(sign>0?k->bid:k->ask)/S-sign*slip;
            double change=sign*(mark-ep);best=std::max(best,change);worst=std::min(worst,change);
            maxgap=std::max(maxgap,k->t-prev);prev=k->t;
        }
        const double xp=(sign>0?final->bid:final->ask)/S-sign*slip;
        r[0]=1;r[1]=tim;r[2]=sign;r[3]=R;r[4]=at->t;r[5]=final->t;r[6]=ep;r[7]=xp;
        r[8]=reason;r[9]=trigger;r[10]=(at->ask-at->bid)/(2*S);r[11]=(final->ask-final->bid)/(2*S);
        r[12]=best;r[13]=worst;r[14]=maxgap;r[15]=final->t-trigger;
    }
}
