// HistData ASCII quotes, entered UTC-5 year round. Output only decision/fill sessions.
#include <charconv>
#include <cstdint>
#include <cstdio>
#include <cmath>
#include <cstdlib>
#include <iostream>
#include <string>
#include <stdexcept>
#include <vector>
#include <algorithm>
#include <limits>
struct Quote { int64_t t; double b,a; };
int integer(const char* t,int n) {
    int v=0;
    for(int i=0;i<n;++i){if(t[i]<'0'||t[i]>'9')throw std::runtime_error("invalid date");v=v*10+t[i]-'0';}return v;
}
int main(int argc,char** argv){
    if(argc!=3)return 2;
    std::ios::sync_with_stdio(false);std::cin.tie(nullptr);
    FILE *out=std::fopen(argv[1],"wb"); if(!out)return 2;
    auto epoch=std::stoll(argv[2]); int64_t previous=-1;
    long long bad=0,unordered=0,kept=0,groups=0,raw=0;
    std::string line; std::vector<Quote> session; int day=-1; bool extra=false;
    auto flush=[&]{
        if(session.empty())return;
        std::stable_sort(session.begin(),session.end(),[](const Quote& a,const Quote& b){return a.t<b.t;});
        Quote z=session.front();
        for(size_t i=1;i<session.size();++i){
            const Quote& q=session[i];
            if(q.t==z.t){z.b=std::min(z.b,q.b);z.a=std::max(z.a,q.a);continue;}
            if(std::fwrite(&z,sizeof(z),1,out)!=1)throw std::runtime_error("write");
            ++groups;z=q;
        }
        if(std::fwrite(&z,sizeof(z),1,out)!=1)throw std::runtime_error("write");
        ++groups;session.clear();
    };
    while(std::getline(std::cin,line)){
        ++raw;const char* s=line.data();
        if(line.size()<25||s[8]!=' '||s[18]!=',')throw std::runtime_error("layout");
        const int hour=integer(s+9,2),d=integer(s+6,2);
        if(day!=d){if(d<day)throw std::runtime_error("day disorder");flush();day=d;extra=false;}
        if(hour<9||(hour>=10&&extra))continue;
        int64_t ms=(((epoch+(d-1)*86400+(hour+5)*3600+integer(s+11,2)*60+integer(s+13,2))*1000)+integer(s+15,3));
        double b,a;auto e=s+line.size();auto vb=std::from_chars(s+19,e,b);if(vb.ec!=std::errc()||vb.ptr==e||*vb.ptr!=',')throw std::runtime_error("bid layout");
        auto va=std::from_chars(vb.ptr+1,e,a);if(va.ec!=std::errc())throw std::runtime_error("ask layout");
        if(!(std::isfinite(b)&&std::isfinite(a)&&b>0&&a>=b)){++bad;continue;}
        if(ms<previous){++unordered;continue;} // Do not backdate late revisions.
        previous=ms;session.push_back({ms,b,a});++kept;
        if(hour>=10)extra=true;
    }
    flush();if(std::fclose(out))throw std::runtime_error("close");
    std::cout<<raw<<" "<<kept<<" "<<groups<<" "<<bad<<" "<<unordered<<"\n";
}
