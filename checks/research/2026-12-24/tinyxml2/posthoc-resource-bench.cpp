// Separate resource-card diagnostic, after E's O(k*h) -> O(k+h) source analysis.
#include "tinyxml2.h"
#include <chrono>
#include <vector>
#include <algorithm>
#include <cstdio>
#include <cstdlib>
using namespace tinyxml2;
static double once(int k,int h){XMLDocument d;auto*src=d.NewElement("source");d.InsertEndChild(src);XMLElement *first=nullptr,*last=nullptr;for(int i=0;i<k;++i){auto*n=d.NewElement("node");if(!first)first=n;last=n;src->InsertEndChild(n);}auto*branch=d.NewElement("branch");src->InsertEndChild(branch);XMLNode*dest=branch;for(int i=0;i<h;++i){auto*n=d.NewElement("child");dest->InsertEndChild(n);dest=n;}auto begin=std::chrono::steady_clock::now();bool ok=dest->SpliceChildren(first,last);auto end=std::chrono::steady_clock::now();if(!ok||src->FirstChild()!=branch||src->LastChild()!=branch||dest->FirstChild()!=first||dest->LastChild()!=last)std::abort();int count=0;for(auto*n=dest->FirstChild();n;n=n->NextSibling()){if(n->Parent()!=dest||++count>k)std::abort();}if(count!=k)std::abort();return std::chrono::duration<double,std::micro>(end-begin).count();}
int main(){const int ks[]={2048,8192,8192},hs[]={32,512,1024};std::printf("[");for(int c=0;c<3;c++){once(ks[c],hs[c]);std::vector<double> t;for(int i=0;i<11;++i)t.push_back(once(ks[c],hs[c]));std::sort(t.begin(),t.end());std::printf("%s{\"k\":%d,\"h\":%d,\"median_us\":%.3f,\"min_us\":%.3f,\"max_us\":%.3f,\"samples\":11}",c?",":"",ks[c],hs[c],t[5],t.front(),t.back());}std::printf("]\n");}
