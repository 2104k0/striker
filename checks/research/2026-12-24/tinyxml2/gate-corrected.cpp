#include "tinyxml2.h"
#include <cassert>
#include <cstdlib>
#include <iostream>
#include <vector>
#include <string>
using namespace tinyxml2;
#define CHECK(x) do{if(!(x)){std::cerr<<"line "<<__LINE__<<": "<<#x<<"\n";return 1;}}while(0)
static bool children(XMLNode* p,std::vector<XMLNode*> expected){XMLNode* n=p->FirstChild();XMLNode* prev=nullptr;for(auto want:expected){if(n!=want||n->Parent()!=p||n->PreviousSibling()!=prev)return false;prev=n;n=n->NextSibling();}if(n||p->LastChild()!=prev)return false;n=p->LastChild();XMLNode* next=nullptr;for(auto it=expected.rbegin();it!=expected.rend();++it){if(n!=*it||n->NextSibling()!=next)return false;next=n;n=n->PreviousSibling();}return n==nullptr&&p->FirstChild()==next;}
int main(int argc,char** argv){if(argc<2)return 2;int c=atoi(argv[1]);XMLDocument d;auto*root=d.NewElement("root");auto*p=d.NewElement("p");auto*q=d.NewElement("q");d.InsertEndChild(root);root->InsertEndChild(p);root->InsertEndChild(q);auto*a=d.NewElement("a");auto*b=d.NewElement("b");auto*cnode=d.NewElement("c");auto*e=d.NewElement("e");auto*x=d.NewElement("x");auto*y=d.NewElement("y");p->InsertEndChild(a);p->InsertEndChild(b);p->InsertEndChild(cnode);p->InsertEndChild(e);q->InsertEndChild(x);q->InsertEndChild(y);a->SetUserData((void*)p);b->SetAttribute("marker",17);auto*leaf=d.NewElement("leaf");b->InsertEndChild(leaf);
if(c==0){CHECK(q->SpliceChildren(b,cnode,x));CHECK(children(p,{a,e}));CHECK(children(q,{x,b,cnode,y}));CHECK(children(b,{leaf}));CHECK(b->IntAttribute("marker")==17);}
if(c==1){CHECK(q->SpliceChildren(a,e));CHECK(children(p,{}));CHECK(children(q,{a,b,cnode,e,x,y}));CHECK(a->GetUserData()==p);}
if(c==2){CHECK(q->SpliceChildren(a,a,y));CHECK(children(p,{b,cnode,e}));CHECK(children(q,{x,y,a}));}
if(c==3){CHECK(p->SpliceChildren(a,b,e));CHECK(children(p,{cnode,e,a,b}));}
if(c==4){CHECK(p->SpliceChildren(cnode,e));CHECK(children(p,{cnode,e,a,b}));}
if(c==5){CHECK(p->SpliceChildren(b,cnode,a));CHECK(children(p,{a,b,cnode,e}));}
if(c==6){CHECK(!p->SpliceChildren(b,cnode,cnode));CHECK(children(p,{a,b,cnode,e}));CHECK(!p->SpliceChildren(a,b,a));CHECK(children(p,{a,b,cnode,e}));}
if(c==7){CHECK(!q->SpliceChildren(e,b,x));CHECK(children(p,{a,b,cnode,e}));CHECK(children(q,{x,y}));}
if(c==8){CHECK(!q->SpliceChildren(b,y));CHECK(!q->SpliceChildren(nullptr,b));CHECK(!q->SpliceChildren(a,nullptr));CHECK(!q->SpliceChildren(a,b,e));auto*u=d.NewElement("unlinked");CHECK(!q->SpliceChildren(u,u));CHECK(u->Parent()==nullptr);CHECK(children(p,{a,b,cnode,e}));CHECK(children(q,{x,y}));}
if(c==9){XMLDocument d2;auto*r2=d2.NewElement("r2");d2.InsertEndChild(r2);CHECK(!r2->SpliceChildren(a,b));CHECK(!q->SpliceChildren(a,b,r2));CHECK(children(p,{a,b,cnode,e}));CHECK(children(q,{x,y}));CHECK(children(r2,{}));}
if(c==10){CHECK(!b->SpliceChildren(a,b));CHECK(!leaf->SpliceChildren(a,cnode));CHECK(children(p,{a,b,cnode,e}));CHECK(children(b,{leaf}));CHECK(children(leaf,{}));}
if(c==11){auto*det=d.NewElement("detached");auto*mid=d.NewElement("mid");auto*inside=d.NewElement("inside");det->InsertEndChild(mid);mid->InsertEndChild(inside);CHECK(!inside->SpliceChildren(mid,mid));CHECK(children(det,{mid}));CHECK(det->Parent()==nullptr);CHECK(children(mid,{inside}));CHECK(q->SpliceChildren(mid,mid,x));CHECK(children(det,{}));CHECK(children(q,{x,mid,y}));CHECK(children(mid,{inside}));}
if(c==12){CHECK(d.SpliceChildren(a,b,root));CHECK(children(&d,{root,a,b}));CHECK(children(p,{cnode,e}));CHECK(!leaf->SpliceChildren(root,b));CHECK(children(&d,{root,a,b}));}
if(c==13){auto*text=d.NewText("text");auto*com=d.NewComment("note");p->InsertFirstChild(text);p->InsertAfterChild(text,com);CHECK(q->SpliceChildren(text,b,y));CHECK(children(p,{cnode,e}));CHECK(children(q,{x,y,text,com,a,b}));CHECK(text->ToText()&&com->ToComment());XMLPrinter printer;d.Print(&printer);CHECK(std::string(printer.CStr()).find("<!--note-->")!=std::string::npos);}
if(c==14){CHECK(q->SpliceChildren(a,e));CHECK(p->SpliceChildren(a,e));CHECK(children(p,{a,b,cnode,e}));CHECK(children(q,{x,y}));d.Clear();CHECK(d.FirstChild()==nullptr);}
return 0;}
