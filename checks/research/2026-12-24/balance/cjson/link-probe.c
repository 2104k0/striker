#include "cJSON.h"
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
extern unsigned long long striker_link_reads;
static size_t live_bytes,peak_bytes,allocs,frees;
typedef union {size_t size; long double align; void *pointer_align;} block_header;
static void *track_malloc(size_t n){block_header *p;if(n>SIZE_MAX-sizeof(*p))return NULL;p=malloc(sizeof(*p)+n);if(!p)return NULL;p->size=n;live_bytes+=n;if(live_bytes>peak_bytes)peak_bytes=live_bytes;++allocs;return p+1;}
static void track_free(void *v){if(v){block_header *p=((block_header*)v)-1;live_bytes-=p->size;++frees;free(p);}}
static void once(size_t n,size_t m,int comma){
 size_t i;size_t *idx=malloc(m*sizeof(*idx));cJSON **out=malloc(m*sizeof(*out));cJSON *array=cJSON_CreateArray();cJSON_Hooks hooks={track_malloc,track_free};if(!idx||!out||!array)abort();
 for(i=0;i<n;++i)if(!cJSON_AddItemToArray(array,cJSON_CreateNumber((double)i)))abort();
 for(i=0;i<m;++i)idx[i]=(i*311)%n;
 if(m)idx[m-1]=n-1;
 cJSON_InitHooks(&hooks);live_bytes=peak_bytes=allocs=frees=0;striker_link_reads=0;
 if(!cJSON_GetArrayItems(array,idx,m,out))abort();
 unsigned long long reads=striker_link_reads;
 cJSON_InitHooks(NULL);
 for(i=0;i<m;++i)if(!out[i]||out[i]->valuedouble!=(double)idx[i])abort();
 if(live_bytes)abort();
 printf("%s{\"n\":%zu,\"m\":%zu,\"link_reads\":%llu,\"peak_hook_bytes\":%zu,\"allocs\":%zu,\"frees\":%zu}",comma?",":"",n,m,reads,peak_bytes,allocs,frees);
 free(idx);free(out);cJSON_Delete(array);
}
int main(void){printf("[");once(2048,128,0);once(8192,128,1);once(8192,2048,1);printf("]\n");return 0;}
