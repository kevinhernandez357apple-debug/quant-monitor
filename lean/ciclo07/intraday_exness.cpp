// Summarize the original indicative Exness bid/ask tape into hourly audit anchors.
#include <iostream>
#include <cstdlib>
#include <cstdio>
#include <cmath>
#include <ctime>
#include <algorithm>
#include <cstring>
int digits(const char* p,int n){int v=0;for(int i=0;i<n;++i){if(p[i]<'0'||p[i]>'9')return -1;v=v*10+(p[i]-'0');}return v;}
struct Hour{long long index=-1,first=0,last=0,n=0;double bo=0,ao=0,bc=0,ac=0,lo=0,hi=0;};
int main(){
  Hour h; int prior_date=0;long long day=0,prev=-1;double qb=0,qa=0;
  auto flush=[&](){if(h.n)std::printf("%lld,%lld,%lld,%.10g,%.10g,%.10g,%.10g,%.10g,%.10g,%lld\n",h.index*3600,h.first/1000,h.last/1000,h.bo,h.ao,h.bc,h.ac,h.lo,h.hi,h.n);};
  auto quote=[&](){if(prev<0)return;long long k=prev/3600000;
    if(k!=h.index){flush();h={};h.index=k;h.first=prev;h.bo=qb;h.ao=qa;h.lo=h.hi=qb;}
    ++h.n;h.last=prev;h.bc=qb;h.ac=qa;h.lo=std::min(h.lo,qb);h.hi=std::max(h.hi,qb);};
  char line[3072];
  while(std::fgets(line,sizeof(line),stdin)){
    char* q=std::strchr(line,',');if(!q)return 2;q=std::strchr(q+1,',');if(!q)return 2;q+=2;
    if(q[4]!='-')continue;
    int y=digits(q,4),m=digits(q+5,2),d=digits(q+8,2),dt=y*10000+m*100+d;
    if(dt!=prior_date){std::tm t={};t.tm_year=y-1900;t.tm_mon=m-1;t.tm_mday=d;day=timegm(&t);prior_date=dt;}
    long long tm=(day+3600*digits(q+11,2)+60*digits(q+14,2)+digits(q+17,2))*1000+digits(q+20,3);
    if(tm<prev)continue;
    char* p=std::strchr(q,',');if(!p)return 2;char* v=nullptr;double b=std::strtod(p+1,&v);if(*v!=',')return 2;double a=std::strtod(v+1,nullptr);
    if(!std::isfinite(b)||!std::isfinite(a)||b<=0||a<b)continue;
    if(tm==prev){qb=std::min(qb,b);qa=std::max(qa,a);}else{quote();prev=tm;qb=b;qa=a;}
  }
  quote();flush();
}
