// Compile received spot L2 deltas into BBO bars and the first published executable
// quote after each minute-boundary delay. The native timestamps are microseconds.
#include <algorithm>
#include <array>
#include <cerrno>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <iostream>
#include <map>
#include <stdexcept>
#include <string>
#include <vector>

using Book=std::map<int64_t,double>;
const int64_t MINUTE=60000000;
struct Decode {
    std::array<double,24> row{};
    int64_t bucket=-1,lasttime=-1;
    long rows=0, valid=0, bad=0, backward=0, gaps=0, resets=0, crossed=0, skipped=0;
    void flush(){ if(bucket>=0&&row[1]>0) { if(fwrite(row.data(),sizeof(double),row.size(),stdout)!=row.size())throw std::runtime_error("write"); } }
    void quote(int64_t t,double bid,double ask,double bq,double aq) {
        if(t<lasttime){++backward;return;}
        lasttime=t;
        if(!(bid>0&&ask>bid&&bq>0&&aq>0)){++crossed;return;}
        const int64_t m=t/MINUTE*MINUTE;
        if(m!=bucket){flush();row={};bucket=m;row[0]=m;}
        const double mid=(bid+ask)/2.;
        if(!row[1]){row[2]=t;row[4]=row[5]=row[6]=mid;}
        row[1]++;row[3]=t;row[5]=std::max(row[5],mid);row[6]=std::min(row[6],mid);
        row[7]=mid; row[8]=bid;row[9]=ask;row[10]=bq;row[11]=aq;
        for(int z=0;z<2;++z){
            const int k=12+6*z;
            const int64_t lag=z?3000000:1000000;
            if(!row[k]&&t>=m+lag&&t<=m+lag+10000000){
                row[k]=t;row[k+1]=bid;row[k+2]=ask;row[k+3]=bq;row[k+4]=aq;row[k+5]=mid;
            }
        }
        ++valid;
    }
};
const char* field(const std::string& line,const char* name){
    auto p=line.find(name);if(p==std::string::npos)throw std::runtime_error(name);
    return line.c_str()+p+strlen(name);
}
void apply(const char* p,Book &book) {
    // The provider format is an array of [decimal-price string, decimal-quantity string].
    while(*p=='['){
        if(p[1]!='"')throw std::runtime_error("bad price");
        char* e=nullptr;double px=strtod(p+2,&e);
        if(strncmp(e,"\",\"",3))throw std::runtime_error("bad quantity field");
        double q=strtod(e+3,&e);
        if(strncmp(e,"\"]",2)||px<=0||q<0)throw std::runtime_error("bad level");
        int64_t key=std::llround(px*1e5);
        if(q==0)book.erase(key);else book[key]=q;
        p=e+2;if(*p==',')++p;
    }
    if(*p!=']')throw std::runtime_error("level array truncated");
}
int main(int argc,char**argv){
    if(argc!=3)return 2;
    std::ios::sync_with_stdio(false);std::cin.tie(nullptr);
    Decode d;std::string line;Book bids,asks;
    std::string topic=std::string("\"topic\":\"orderbook.200.")+argv[2]+"\"";
    const bool kraken=std::string(argv[1])=="Kraken";
    std::string pair=argv[2];int64_t lastu=-1;bool state=false;
    // Group equal publication timestamps before sampling a fill to avoid using
    // an arbitrary transient level within one indistinguishable timestamp.
    int64_t pending=-1;std::array<double,4> last{};
    auto buffer=[&](int64_t t,double b,double a,double x,double y){
        if(t<pending){++d.backward;return;}
        if(pending>=0&&t>pending)d.quote(pending,last[0],last[1],last[2],last[3]);
        pending=t;last={b,a,x,y};
    };
    try {
        while(std::getline(std::cin,line)){
            ++d.rows;
            if(kraken){
                if(d.rows==1){
                    if(line.find("exchange,symbol,timestamp,local_timestamp,ask_amount,ask_price,bid_price,bid_amount")!=0)throw std::runtime_error("Unexpected CSV header");continue;
                }
                const char* s=line.c_str();const char* a=strchr(s,',');const char* b=a?strchr(a+1,','):nullptr;
                if(!b||std::string(s,a-s)!="kraken"||std::string(a+1,b-a-1)!=pair)throw std::runtime_error("bad venue/symbol");
                char* end=nullptr;const char* v=b+1;double nums[6]={};
                for(int i=0;i<6;++i){nums[i]=strtod(v,&end);if(end==v||(i<5&&*end!=','))throw std::runtime_error("CSV truncated");v=end+1;}
                // Receiver clock is explicit even where the exchange lacks a standalone timestamp.
                buffer(static_cast<int64_t>(nums[1]),nums[4],nums[3],nums[5],nums[2]);
            }else{
                if(line.find(topic)==std::string::npos)throw std::runtime_error("spot topic mismatch");
                int64_t t=strtoll(field(line,"\"ts\":"),nullptr,10)*1000;
                int64_t u=strtoll(field(line,"\"u\":"),nullptr,10);
                bool snapshot=line.find("\"type\":\"snapshot\"")!=std::string::npos;
                if(snapshot){bids.clear();asks.clear();state=true;++d.resets;}
                else if(line.find("\"type\":\"delta\"")==std::string::npos)throw std::runtime_error("unknown update");
                if(!snapshot&&u!=lastu+1){++d.gaps;state=false;}
                lastu=u;
                if(!state){++d.skipped;buffer(t,0,0,0,0);continue;}
                apply(field(line,"\"b\":["),bids);apply(field(line,"\"a\":["),asks);
                if(bids.empty()||asks.empty()){buffer(t,0,0,0,0);continue;}
                auto b=bids.rbegin(),a=asks.rbegin();(void)a;
                auto ask=asks.begin();
                buffer(t,b->first/1e5,ask->first/1e5,b->second,ask->second);
            }
        }
        if(pending>=0)d.quote(pending,last[0],last[1],last[2],last[3]);d.flush();
    }catch(const std::exception& e){std::cerr<<"line "<<d.rows<<" "<<e.what()<<"\n";return 3;}
    std::cerr<<"{\"events\":"<<d.rows<<",\"valid_published_times\":"<<d.valid<<",\"backward\":"<<d.backward
             <<",\"crossed_or_invalid\":"<<d.crossed<<",\"update_gaps\":"<<d.gaps<<",\"snapshots\":"<<d.resets
             <<",\"quarantined_deltas\":"<<d.skipped<<"}\n";
}
