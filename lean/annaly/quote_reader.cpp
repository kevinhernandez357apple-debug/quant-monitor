// Aggregate published Exness CSV ticks in source order, without quantizing prices or time.
#include <algorithm>
#include <charconv>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>

int digits(const char* s, int n) {
    int value=0;
    for (int i=0;i<n;++i) {
        if (s[i]<'0'||s[i]>'9') return -100000;
        value=value*10+s[i]-'0';
    }
    return value;
}
int main(int argc,char** argv) {
    if (argc!=4 && argc!=5) return 1;
    const char* ym=argv[1];
    const long long month_start=std::atoll(argv[2]);
    const int days=std::atoi(argv[3]);
    const char header[]="\"Exness\",\"Symbol\",\"Timestamp\",\"Bid\",\"Ask\"";
    const char* symbol = std::getenv("QM_QUOTE_SYMBOL");
    const std::string prefix = std::string("\"exness\",\"") + (symbol ? symbol : "XAUUSD") + "\",\"";
    char line[1024];
    if (!std::fgets(line,sizeof(line),stdin) || std::strncmp(line,header,sizeof(header)-1)!=0) return 2;
    long long last=-1, count=0;
    static_assert(sizeof(double)==8 && sizeof(long long)==8);
    while (std::fgets(line,sizeof(line),stdin)) {
        const size_t length=std::strlen(line);
        if (length<prefix.size()+30 || std::strncmp(line,prefix.c_str(),prefix.size())) { std::fprintf(stderr,"row=%lld error=3: %.87s",count+1,line); return 3; }
        char* stamp=line+prefix.size();
        if (std::strncmp(stamp,ym,7) || stamp[7]!='-' || stamp[10]!=' ' || stamp[13]!=':' ||
            stamp[16]!=':' || stamp[19]!='.' || std::strncmp(stamp+23,"Z\",",3)) { std::fprintf(stderr,"row=%lld error=4: %.87s",count+1,line); return 4; }
        int d=digits(stamp+8,2), h=digits(stamp+11,2), m=digits(stamp+14,2);
        int s=digits(stamp+17,2), ms=digits(stamp+20,3);
        if ((argc==5 && d!=std::atoi(argv[4]))||d<1||d>days||h<0||h>=24||m<0||m>=60||s<0||s>=60||ms<0) { std::fprintf(stderr,"row=%lld error=5: %.87s",count+1,line); return 5; }
        long long slot=month_start+86400LL*(d-1)+3600LL*h;
        long long time_ms=1000*(slot+60*m+s)+ms;
        if (time_ms<last) { std::fprintf(stderr,"row=%lld error=6: %.87s",count+1,line); return 6; }
        double bid, ask;
        char* end=line+length;
        auto r=std::from_chars(stamp+26,end,bid);
        if (r.ec!=std::errc{} || r.ptr>=end || *r.ptr!=',') { std::fprintf(stderr,"row=%lld error=7: %.87s",count+1,line); return 7; }
        auto q=std::from_chars(r.ptr+1,end,ask);
        if (q.ec!=std::errc{} || std::strspn(q.ptr,"\r\n")!=static_cast<size_t>(end-q.ptr) ||
            !std::isfinite(bid)||!std::isfinite(ask)||bid<=0||ask<bid) { std::fprintf(stderr,"row=%lld error=8: %.87s",count+1,line); return 8; }
        if(std::fwrite(&time_ms,8,1,stdout)!=1 || std::fwrite(&bid,8,1,stdout)!=1 || std::fwrite(&ask,8,1,stdout)!=1)return 10;
        ++count;last=time_ms;
    }
    return (std::ferror(stdin)||!count)?9:0;
}
