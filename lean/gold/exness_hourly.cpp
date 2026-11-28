// Aggregate published Exness CSV ticks in source order, without quantizing prices or time.
#include <algorithm>
#include <charconv>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>

struct Side {
    double open, high, low, close;
    void reset(double x) { open = high = low = close = x; }
    void update(double x) { high = std::max(high,x); low = std::min(low,x); close=x; }
};
int digits(const char* s, int n) {
    int value=0;
    for (int i=0;i<n;++i) {
        if (s[i]<'0'||s[i]>'9') return -100000;
        value=value*10+s[i]-'0';
    }
    return value;
}
int main(int argc,char** argv) {
    if (argc!=4) return 1;
    const char* ym=argv[1];
    const long long month_start=std::atoll(argv[2]);
    const int days=std::atoi(argv[3]);
    const char header[]="\"Exness\",\"Symbol\",\"Timestamp\",\"Bid\",\"Ask\"";
    const char prefix[]="\"exness\",\"XAUUSD\",\"";
    char line[1024];
    if (!std::fgets(line,sizeof(line),stdin) || std::strncmp(line,header,sizeof(header)-1)!=0) return 2;
    long long hour=-1, first=-1, last=-1, count=0;
    Side b{},a{};
    auto emit = [&]() {
        if (count) std::printf("%lld,%lld,%lld,%lld,%.12g,%.12g,%.12g,%.12g,%.12g,%.12g,%.12g,%.12g\n",
            hour,first,last,count,b.open,b.high,b.low,b.close,a.open,a.high,a.low,a.close);
    };
    while (std::fgets(line,sizeof(line),stdin)) {
        const size_t length=std::strlen(line);
        if (length<sizeof(prefix)-1+30 || std::strncmp(line,prefix,sizeof(prefix)-1)) return 3;
        char* stamp=line+sizeof(prefix)-1;
        if (std::strncmp(stamp,ym,7) || stamp[7]!='-' || stamp[10]!=' ' || stamp[13]!=':' ||
            stamp[16]!=':' || stamp[19]!='.' || std::strncmp(stamp+23,"Z\",",3)) return 4;
        int d=digits(stamp+8,2), h=digits(stamp+11,2), m=digits(stamp+14,2);
        int s=digits(stamp+17,2), ms=digits(stamp+20,3);
        if (d<1||d>days||h<0||h>=24||m<0||m>=60||s<0||s>=60||ms<0) return 5;
        long long slot=month_start+86400LL*(d-1)+3600LL*h;
        long long time_ms=1000*(slot+60*m+s)+ms;
        if (time_ms<last) return 6;
        double bid, ask;
        char* end=line+length;
        auto r=std::from_chars(stamp+26,end,bid);
        if (r.ec!=std::errc{} || r.ptr>=end || *r.ptr!=',') return 7;
        auto q=std::from_chars(r.ptr+1,end,ask);
        if (q.ec!=std::errc{} || std::strspn(q.ptr,"\r\n")!=static_cast<size_t>(end-q.ptr) ||
            !std::isfinite(bid)||!std::isfinite(ask)||bid<=0||ask<bid) return 8;
        if (slot!=hour) { emit(); hour=slot; first=time_ms; count=0; b.reset(bid); a.reset(ask); }
        b.update(bid); a.update(ask); last=time_ms; ++count;
    }
    emit();
    return (std::ferror(stdin)||!count)?9:0;
}
