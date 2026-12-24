#include <yaml.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <limits.h>
#include <stdint.h>
static int passed=0,total=0;
static void req(int ok,const char* msg){if(!ok){fprintf(stderr,"fixture setup failed: %s\n",msg);exit(3);}}
#ifndef STOCK_ONLY
static long fail_after=-1, allocation_calls=0;static int track=0;
void *__real_malloc(size_t);void *__real_calloc(size_t,size_t);void *__real_realloc(void*,size_t);
static int allocation_fails(void){if(!track)return 0;long c=allocation_calls++;return fail_after>=0&&c==fail_after;}
void *__wrap_malloc(size_t n){return allocation_fails()?NULL:__real_malloc(n);}
void *__wrap_calloc(size_t n,size_t s){return allocation_fails()?NULL:__real_calloc(n,s);}
void *__wrap_realloc(void*p,size_t n){return allocation_fails()?NULL:__real_realloc(p,n);}
static void count(const char* label,const yaml_document_t* doc,size_t want){size_t out=SIZE_MAX-19;int rc=yaml_document_get_reachable_node_count(doc,&out);++total;if(rc==1&&out==want){++passed;printf("PASS %s (%zu)\n",label,out);}else printf("FAIL %s rc=%d got=%zu expected=%zu\n",label,rc,out,want);}
static void invalid(const char* label,const yaml_document_t* doc){size_t out=SIZE_MAX-19;int rc=yaml_document_get_reachable_node_count(doc,&out);++total;if(rc==0&&out==SIZE_MAX-19){++passed;printf("PASS %s unchanged\n",label);}else printf("FAIL %s rc=%d got=%zu\n",label,rc,out);}
static void check(const char*label,int ok){++total;if(ok){++passed;printf("PASS %s\n",label);}else printf("FAIL %s\n",label);}
#else
static void count(const char*label,const yaml_document_t*doc,size_t want){(void)label;(void)doc;(void)want;}
static void invalid(const char*label,const yaml_document_t*doc){(void)label;(void)doc;}
#endif
static void init(yaml_document_t *d){req(yaml_document_initialize(d,NULL,NULL,NULL,1,1),"document init");}
static int seq(yaml_document_t*d){int x=yaml_document_add_sequence(d,NULL,YAML_BLOCK_SEQUENCE_STYLE);req(x>0,"sequence");return x;}
static int map(yaml_document_t*d){int x=yaml_document_add_mapping(d,NULL,YAML_BLOCK_MAPPING_STYLE);req(x>0,"mapping");return x;}
static int scalar(yaml_document_t*d,const char*s){int x=yaml_document_add_scalar(d,NULL,(const unsigned char*)s,(int)strlen(s),YAML_PLAIN_SCALAR_STYLE);req(x>0,"scalar");return x;}
static void edge(yaml_document_t*d,int a,int b){req(yaml_document_append_sequence_item(d,a,b),"sequence edge");}
static void pair(yaml_document_t*d,int a,int b,int c){req(yaml_document_append_mapping_pair(d,a,b,c),"mapping pair");}
int main(void){
 yaml_document_t d;init(&d);invalid("null document",NULL);count("empty",&d,0);
 #ifndef STOCK_ONLY
 check("null output",yaml_document_get_reachable_node_count(&d,NULL)==0);
 #endif
 yaml_document_delete(&d);
 init(&d);scalar(&d,"root");scalar(&d,"unused");count("scalar root and unused scalar",&d,1);yaml_document_delete(&d);
 {yaml_parser_t p;const char *s="&root [*root, &child [text], *child]";req(yaml_parser_initialize(&p),"parser init");yaml_parser_set_input_string(&p,(const unsigned char*)s,strlen(s));req(yaml_parser_load(&p,&d),"parse cyclic shared aliases");count("parsed aliases and self-cycle",&d,3);yaml_document_delete(&d);yaml_parser_delete(&p);}
 init(&d);int r=map(&d),k=scalar(&d,"key"),q=seq(&d),v=scalar(&d,"value"),orphan=seq(&d);req(r==1&&k==2&&q==3&&v==4&&orphan==5,"node identities");pair(&d,r,k,q);pair(&d,r,v,v);edge(&d,q,v);edge(&d,q,r);edge(&d,orphan,r);
 yaml_node_t *on=yaml_document_get_node(&d,orphan);on->data.sequence.items.start[0]=INT_MAX;
 count("mapping keys and values, sharing and cycle, invalid unreachable ignored",&d,4);
 yaml_node_t *qn=yaml_document_get_node(&d,q);yaml_node_item_t saved=qn->data.sequence.items.start[0];
 const int bad[]={0,-1,INT_MAX,6};const char*names[]={"zero reachable reference","negative reachable reference","huge reachable reference","out-of-range reachable reference"};for(size_t i=0;i<sizeof bad/sizeof bad[0];i++){qn->data.sequence.items.start[0]=bad[i];invalid(names[i],&d);}qn->data.sequence.items.start[0]=saved;
 yaml_node_t* vn=yaml_document_get_node(&d,v);yaml_node_type_t old=vn->type;vn->type=YAML_NO_NODE;invalid("invalid reachable node kind",&d);vn->type=old;
 yaml_node_t* rn=yaml_document_get_node(&d,r);int mk=rn->data.mapping.pairs.start[0].key;rn->data.mapping.pairs.start[0].key=INT_MAX;invalid("invalid mapping key",&d);rn->data.mapping.pairs.start[0].key=mk;int mv=rn->data.mapping.pairs.start[0].value;rn->data.mapping.pairs.start[0].value=-1;invalid("invalid mapping value",&d);rn->data.mapping.pairs.start[0].value=mv;
 #ifndef STOCK_ONLY
 unsigned char doc_bytes[sizeof d];memcpy(doc_bytes,&d,sizeof d);int before_a=qn->data.sequence.items.start[0],before_b=qn->data.sequence.items.start[1];count("repeat count",&d,4);check("document and nested edges unchanged",memcmp(doc_bytes,&d,sizeof d)==0&&qn->data.sequence.items.start[0]==before_a&&qn->data.sequence.items.start[1]==before_b&&on->data.sequence.items.start[0]==INT_MAX);
 #endif
 on->data.sequence.items.start[0]=r;yaml_document_delete(&d);
 init(&d);const int n=30000;int prev=seq(&d);for(int i=1;i<n;i++){int x=seq(&d);edge(&d,prev,x);prev=x;}edge(&d,prev,1);count("deep cyclic graph",&d,n);
 #ifndef STOCK_ONLY
 size_t out=SIZE_MAX-19;track=1;allocation_calls=0;fail_after=-1;int ok=yaml_document_get_reachable_node_count(&d,&out);track=0;long allocs=allocation_calls;req(ok==1&&out==(size_t)n,"successful allocation baseline");int good=1;for(long i=0;i<allocs;i++){out=SIZE_MAX-19;allocation_calls=0;fail_after=i;track=1;int rc=yaml_document_get_reachable_node_count(&d,&out);track=0;if(rc!=0||out!=SIZE_MAX-19)good=0;}fail_after=-1;printf("ALLOCATION_SITES %ld\n",allocs);if(allocs>0)check("every observed allocation failure preserves output",good);else printf("SKIP allocation failure (no wrapped allocations observed)\n");
 #endif
 yaml_document_delete(&d);init(&d);r=seq(&d);v=scalar(&d,"shared");for(int i=0;i<40000;i++)edge(&d,r,v);count("high fan-in counts shared node once",&d,2);yaml_document_delete(&d);
 #ifndef STOCK_ONLY
 printf("TOTAL %d/%d\n",passed,total);return passed==total?0:1;
 #else
 puts("STOCK_FIXTURE_OK");return 0;
 #endif
}
