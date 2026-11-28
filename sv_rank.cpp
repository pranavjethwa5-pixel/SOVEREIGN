#include <algorithm>
#include <vector>
#include <cstdint>
#include <cmath>
#include <limits>
#include <cstring>
struct Record {double rank;uint32_t domain,channel,added,id;};
struct Score {double value;uint32_t added,id;};
static bool less_domain(const Score&a,const Score&b){
 if(a.value!=b.value)return a.value>b.value;
 if(a.added!=b.added)return a.added>b.added;
 return a.id<b.id;
}
static bool less_level(const Score&a,const Score&b){
 if(a.value!=b.value)return a.value>b.value;
 return a.id<b.id;
}
extern "C" __declspec(dllexport) int sv_rank(const Record* records,uint32_t n,const double* topics,uint32_t nd,const double* channels,uint32_t nc,const uint8_t* opened,uint32_t* output){
 if(!records||!topics||!channels||!opened||!output||!nd||!nc||n>2000000||nd>4096||nc>2000000)return -1;
 try{
  std::vector<std::vector<Score>> groups(nd);
  for(uint32_t i=0;i<n;i++){
   const auto &r=records[i];if(r.domain>=nd||r.channel>=nc||r.id>=n||!std::isfinite(r.rank))return -2;
   double score=r.rank+std::min(15.0,1.6*topics[r.domain])+std::min(9.0,1.5*channels[r.channel])-(opened[r.id]?18.0:0.0);
   groups[r.domain].push_back({score,r.added,r.id});
  }
  size_t levels=0;
  for(auto& g:groups){std::sort(g.begin(),g.end(),less_domain);levels=std::max(levels,g.size());}
  std::vector<Score> level;level.reserve(nd);uint32_t out=0;
  for(size_t p=0;p<levels;p++){
   level.clear();for(const auto& g:groups)if(p<g.size())level.push_back(g[p]);
   std::sort(level.begin(),level.end(),less_level);
   for(const auto& v:level)output[out++]=v.id;
  }
  return out==n?static_cast<int>(out):-3;
 }catch(...){return -4;}
}

