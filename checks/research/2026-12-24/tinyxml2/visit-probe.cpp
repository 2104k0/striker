#include "tinyxml2.h"
#include <cstdio>
#include <initializer_list>
#include <cstdlib>
using namespace tinyxml2;
extern unsigned long long striker_ancestor_visits, striker_range_visits;
static void check(bool safe,int k,int h,bool comma){
  XMLDocument doc;
  auto* src=doc.NewElement("src");doc.InsertEndChild(src);
  XMLNode *first=nullptr,*last=nullptr;
  for(int i=0;i<k;++i){
    auto* n=doc.NewElement("n");
    if(!first)first=n;
    last=n;
    src->InsertEndChild(n);
  }
  auto* branch=doc.NewElement("branch");src->InsertEndChild(branch);
  XMLNode* dest=safe?static_cast<XMLNode*>(branch):last;
  for(int i=0;i<h;++i){auto* n=doc.NewElement("child");dest->InsertEndChild(n);dest=n;}
  striker_ancestor_visits=striker_range_visits=0;
  bool ok=dest->SpliceChildren(first,last);
  const auto av=striker_ancestor_visits,rv=striker_range_visits;
  if(ok!=safe)std::abort();
  if(safe){
    if(src->FirstChild()!=branch||src->LastChild()!=branch||dest->FirstChild()!=first||dest->LastChild()!=last)std::abort();
    int count=0;for(auto* n=dest->FirstChild();n;n=n->NextSibling()){if(n->Parent()!=dest||++count>k)std::abort();}
    if(count!=k)std::abort();
  }else if(src->FirstChild()!=first||src->LastChild()!=branch||last->Parent()!=src||last->NextSibling()!=branch)std::abort();
  std::printf("%s{\"safe\":%s,\"k\":%d,\"h\":%d,\"ancestor_visits\":%llu,\"range_visits\":%llu,\"total_cycle_visits\":%llu}",comma?",":"",safe?"true":"false",k,h,av,rv,av+rv);
}
int main(){const int ks[]={2048,8192,8192},hs[]={32,512,1024};std::printf("[");bool comma=false;for(int i=0;i<3;i++){for(bool safe:{true,false}){check(safe,ks[i],hs[i],comma);comma=true;}}std::printf("]\n");}
