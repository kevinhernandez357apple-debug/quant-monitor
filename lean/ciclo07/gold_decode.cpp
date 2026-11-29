#include <algorithm>
#include <charconv>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cmath>

struct Quote {int64_t time;int32_t bid,ask;};
int digits(const char* p,int n) {
    int v=0; for(int i=0;i<n;++i){if(p[i]<'0'||p[i]>'9')return -1000;v=v*10+p[i]-'0';} return v;
}
int main(int argc,char** argv){
    if(argc!=4)return 2;
    const bool hist=std::strcmp(argv[1],"HistData")==0;const auto epoch=std::atoll(argv[2]);
    FILE* out=std::fopen(argv[3],"wb");if(!out)return 2;char line[2048];
    Quote prior={-1,0,0};long long count=0,skipped=0,dup=0,late=0,first=0;
    auto emit=[&](){if(prior.time<0)return;if(!count)first=prior.time; ++count;if(fwrite(&prior,sizeof(prior),1,out)!=1)std::exit(3);};
    while(std::fgets(line,sizeof(line),stdin)){
        const int length=std::strlen(line);const char *p=line,*v;int day,h,m,s,ms;
        if(hist){
            if(length<25||p[8]!=' '||p[18]!=',')return 4;
            day=digits(p+6,2);h=digits(p+9,2)+5;m=digits(p+11,2);s=digits(p+13,2);ms=digits(p+15,3);v=p+19;
        }else{
            if(std::strncmp(line,"\"Exness\",",9)==0)continue;
            const char prefix[]="\"exness\",\"XAUUSD\",\"";
            if(std::strncmp(line,prefix,sizeof(prefix)-1))return 5;
            p+=sizeof(prefix)-1;if(p[23]!='Z'||p[25]!=',')return 6;
            day=digits(p+8,2);h=digits(p+11,2);m=digits(p+14,2);s=digits(p+17,2);ms=digits(p+20,3);v=p+26;
        }
        const int64_t t=(epoch+(day-1)*86400+h*3600+m*60+s)*1000+ms;
        double bid,ask;auto b=std::from_chars(v,line+length,bid);
        if(b.ec!=std::errc{}||b.ptr==line+length||*b.ptr!=',')return 7;
        auto a=std::from_chars(b.ptr+1,line+length,ask);
        if(a.ec!=std::errc{}||!std::isfinite(bid)||!std::isfinite(ask)||bid<=0||ask<bid){++skipped;continue;}
        auto ib=std::llround(bid*1e5),ia=std::llround(ask*1e5);
        if(ia>INT32_MAX||std::abs(bid-ib/1e5)>1e-8||std::abs(ask-ia/1e5)>1e-8)return 8;
        if(t<prior.time){++late;continue;}
        if(t==prior.time){++dup;prior.bid=std::min(prior.bid,(int32_t)ib);prior.ask=std::max(prior.ask,(int32_t)ia);}
        else{emit();prior={t,(int32_t)ib,(int32_t)ia};}
    }
    emit(); bool bad=std::ferror(stdin)||std::ferror(out);if(std::fclose(out)||bad||!count)return 9;
    std::printf("{\"count\":%lld,\"invalid\":%lld,\"backwards\":%lld,\"same_ms\":%lld,\"start\":%lld,\"end\":%lld}",count,skipped,late,dup,first,(long long)prior.time);
}
