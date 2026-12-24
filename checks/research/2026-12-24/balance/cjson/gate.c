#include "cJSON.h"
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <string.h>
#define CHECK(x) do { if(!(x)){fprintf(stderr,"line %d: %s\n",__LINE__,#x);return 1;} }while(0)
static size_t allocs, frees;static int fail_after=-1;
static void *hook_malloc(size_t n){if(fail_after==0){++allocs;return NULL;}if(fail_after>0)--fail_after;++allocs;return malloc(n);}
static void hook_free(void *p){if(p){++frees;free(p);}}
static cJSON *mk(size_t n){cJSON *a=cJSON_CreateArray();size_t i;for(i=0;i<n;++i){if(!cJSON_AddItemToArray(a,cJSON_CreateNumber((double)i)))abort();}return a;}
static int all_same(cJSON **out,size_t n,cJSON *sentinel){size_t i;for(i=0;i<n;++i){if(out[i]!=sentinel)return 0;}return 1;}
int main(int argc,char **argv){
  int test=argc>1?atoi(argv[1]):-1;
  cJSON *a=mk(5),*object=cJSON_CreateObject(),*sentinel=cJSON_CreateNull();
  cJSON *out[4]={sentinel,sentinel,sentinel,sentinel};
  size_t idx[]={3,0,3,1};
  cJSON_Hooks hooks={hook_malloc,hook_free};
  switch(test){
    case 0:
      CHECK(cJSON_GetArrayItems(a,idx,4,out));CHECK(out[0]==cJSON_GetArrayItem(a,3)&&out[1]==cJSON_GetArrayItem(a,0)&&out[2]==out[0]&&out[3]==cJSON_GetArrayItem(a,1));CHECK(cJSON_GetArraySize(a)==5);break;
    case 1:
      cJSON_InitHooks(&hooks);allocs=frees=0;CHECK(cJSON_GetArrayItems(a,NULL,0,NULL));CHECK(allocs==0&&frees==0);cJSON_InitHooks(NULL);break;
    case 2:
      CHECK(!cJSON_GetArrayItems(NULL,idx,4,out));CHECK(all_same(out,4,sentinel));
      CHECK(!cJSON_GetArrayItems(object,idx,4,out));CHECK(all_same(out,4,sentinel));
      CHECK(!cJSON_GetArrayItems(object,NULL,0,NULL));break;
    case 3:
      CHECK(!cJSON_GetArrayItems(a,NULL,4,out));CHECK(all_same(out,4,sentinel));CHECK(!cJSON_GetArrayItems(a,idx,4,NULL));break;
    case 4:
      idx[3]=5;CHECK(!cJSON_GetArrayItems(a,idx,4,out));CHECK(all_same(out,4,sentinel));break;
    case 5:
      idx[1]=SIZE_MAX;CHECK(!cJSON_GetArrayItems(a,idx,4,out));CHECK(all_same(out,4,sentinel));break;
    case 6:
      idx[0]=idx[1]=idx[2]=idx[3]=4;CHECK(cJSON_GetArrayItems(a,idx,4,out));CHECK(all_same(out,4,cJSON_GetArrayItem(a,4)));break;
    case 7:
      cJSON_InitHooks(&hooks);allocs=frees=0;fail_after=0;CHECK(!cJSON_GetArrayItems(a,idx,SIZE_MAX,out));CHECK(all_same(out,4,sentinel));CHECK(allocs==0);cJSON_InitHooks(NULL);fail_after=-1;break;
    case 8:
      cJSON_InitHooks(&hooks);allocs=frees=0;fail_after=0;
      {cJSON_bool ok=cJSON_GetArrayItems(a,idx,4,out);if(allocs){CHECK(!ok);CHECK(all_same(out,4,sentinel));CHECK(frees==0);}else{CHECK(ok);CHECK(out[0]==cJSON_GetArrayItem(a,3));}}
      cJSON_InitHooks(NULL);fail_after=-1;break;
    case 9:
      cJSON_InitHooks(&hooks);allocs=frees=0;CHECK(cJSON_GetArrayItems(a,idx,4,out));CHECK(allocs==frees);cJSON_InitHooks(NULL);
      CHECK(out[0]==cJSON_GetArrayItem(a,3)&&out[1]==cJSON_GetArrayItem(a,0));break;
    case 10:
      cJSON_InitHooks(&hooks);allocs=frees=0;idx[3]=5;CHECK(!cJSON_GetArrayItems(a,idx,4,out));CHECK(allocs==frees);CHECK(all_same(out,4,sentinel));cJSON_InitHooks(NULL);break;
    case 11:
      {size_t n=1024,m=4096,i;size_t *is=malloc(m*sizeof(*is));cJSON **ys=malloc(m*sizeof(*ys));cJSON *large=mk(n);
      CHECK(is&&ys&&large);for(i=0;i<m;++i)is[i]=(i*311)%n;
      CHECK(cJSON_GetArrayItems(large,is,m,ys));for(i=0;i<m;++i)CHECK(ys[i]->valuedouble==(double)is[i]);free(is);free(ys);cJSON_Delete(large);}
      break;
    case 12:
      {cJSON *empty=mk(0);CHECK(cJSON_GetArrayItems(empty,NULL,0,NULL));CHECK(!cJSON_GetArrayItems(empty,idx,4,out));CHECK(all_same(out,4,sentinel));cJSON_Delete(empty);}break;
    default: return 2;
  }
  cJSON_Delete(a);cJSON_Delete(object);cJSON_Delete(sentinel);return 0;
}
