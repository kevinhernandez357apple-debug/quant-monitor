// Convert an official monthly quote file to chronological, conservative millisecond quotes.
// Output is private. No size or depth is invented.
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <ctime>
#include <cstdint>
#include <cmath>
#include <algorithm>
int digits(const char* p, int n) { int x=0; for (int i=0; i<n; ++i) { if(p[i]<'0'||p[i]>'9')return -1000000; x=x*10+p[i]-'0'; } return x; }
struct Quote { int64_t t; double bid, ask; };
int main(int argc,char** argv) {
    const bool original=argc>1 && std::strcmp(argv[1],"HistData")==0;
    char line[2048]; Quote previous={-1,0,0}; int y=0,m=0,d=0,last_date=-1;
    int64_t midnight=0; long long discarded=0,agg=0,n=0,selected=0,crossed=0,backwards=0;
    auto emit=[&](){if(previous.t<0)return;long long clock=(previous.t/1000)%86400;
        if(clock>=14*3600 && clock<16*3600) {if (fwrite(&previous,sizeof(previous),1,stdout)!=1) std::exit(3); ++selected;}};
    while(std::fgets(line,sizeof(line),stdin)) {
        const char *t=line,*bp=nullptr;int hr,mn,ss,ms;
        if(original) {
            if(std::strlen(t)<24 || t[8]!=' '||t[18]!=','){++discarded;continue;}
            y=digits(t,4);m=digits(t+4,2);d=digits(t+6,2);hr=digits(t+9,2);
            mn=digits(t+11,2);ss=digits(t+13,2);ms=digits(t+15,3);bp=t+19;
        } else {
            const char* a=std::strchr(t,','); if(!a) return 2;
            const char* b=std::strchr(a+1,','); if(!b) return 2;t=b+2;
            if(t[4]!='-'){++discarded;continue;}
            y=digits(t,4);m=digits(t+5,2);d=digits(t+8,2);hr=digits(t+11,2);mn=digits(t+14,2);
            ss=digits(t+17,2);ms=digits(t+20,3);bp=std::strchr(t,',')+1;
        }
        int key=y*10000+m*100+d;
        if(key!=last_date){std::tm dt={};dt.tm_year=y-1900;dt.tm_mon=m-1;dt.tm_mday=d;
            midnight=(int64_t)timegm(&dt)+(original?5*3600:0);last_date=key;}
        int64_t now=(midnight+hr*3600+mn*60+ss)*1000+ms;
        // Parse prices only in the two-hour evaluation session.
        int clock=(now/1000)%86400;
        if(clock<14*3600 || clock>=16*3600) continue;
        char* split=nullptr;
        double bid=strtod(bp,&split); if(!split||*split!=',')return 2;double ask=strtod(split+1,nullptr);
        if(!std::isfinite(ask)||!std::isfinite(bid)||bid<=0||bid>ask){++crossed;continue;}
        if(now<previous.t){++backwards;continue;}
        ++n;
        if(now==previous.t){++agg;previous.bid=std::min(previous.bid,bid);previous.ask=std::max(previous.ask,ask);}
        else {emit();previous={now,bid,ask};}
    }
    emit();
    std::fprintf(stderr,"{\"session_raw\":%lld,\"session_distinct\":%lld,\"same_ms\":%lld,\"crossed_invalid\":%lld,\"backward\":%lld,\"headers_or_invalid\":%lld}\n",n,selected,agg,crossed,backwards,discarded);
    return std::ferror(stdin)||std::ferror(stdout);
}
