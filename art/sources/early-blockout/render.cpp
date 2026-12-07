// Offline ray tracer for the still study. No GPU or third-party libraries required.
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <cstdlib>
#include <fstream>
#include <iostream>
#include <limits>
#include <string>
#include <vector>
using namespace std;
struct V { float x=0,y=0,z=0;
 V operator+(V b)const{return{x+b.x,y+b.y,z+b.z};} V operator-(V b)const{return{x-b.x,y-b.y,z-b.z};}
 V operator*(float s)const{return{x*s,y*s,z*s};} V operator*(V b)const{return{x*b.x,y*b.y,z*b.z};}
 float at(int i)const{return i==0?x:i==1?y:z;} };
float dot(V a,V b){return a.x*b.x+a.y*b.y+a.z*b.z;} V cross(V a,V b){return{a.y*b.z-a.z*b.y,a.z*b.x-a.x*b.z,a.x*b.y-a.y*b.x};}
V unit(V a){return a*(1.f/sqrt(max(1e-14f,dot(a,a))));} float sat(float v){return clamp(v,0.f,1.f);}
V mix(V a,V b,float f){return a*(1-f)+b*f;} float fract(float v){return v-floor(v);}
uint32_t hash32(uint32_t a){a^=a>>16;a*=0x7feb352d;a^=a>>15;a*=0x846ca68b;return a^(a>>16);}
float rnd(int x,int y,int z=0){return (hash32(uint32_t(x)*374761393u+uint32_t(y)*668265263u+uint32_t(z)*69069u)&65535)/65535.f;}
float noise(float x,float y){int ix=floor(x),iy=floor(y);float a=fract(x),b=fract(y);a=a*a*(3-2*a);b=b*b*(3-2*b);
return (1-b)*(rnd(ix,iy)*(1-a)+rnd(ix+1,iy)*a)+b*(rnd(ix,iy+1)*(1-a)+rnd(ix+1,iy+1)*a);}
float fb(float x,float y){return .55f*noise(x,y)+.27f*noise(x*2.03f+14,y*2.02f)+.13f*noise(x*4.13f,y*4.13f+22)+.05f*noise(x*8.3f,y*8.3f);}
struct Tri{V a,e1,e2,n,lo,hi,cent,col;int mat=0;};
struct Node{V lo,hi;int begin=0,end=0,l=-1,r=-1;};
vector<Tri>T;vector<Node>B; vector<int>order;
V vmin(V a,V b){return{min(a.x,b.x),min(a.y,b.y),min(a.z,b.z)};} V vmax(V a,V b){return{max(a.x,b.x),max(a.y,b.y),max(a.z,b.z)};}
int build(int a,int b){Node n;V low{1e20,1e20,1e20}, high=low*(-1);for(int i=a;i<b;i++){auto&t=T[order[i]];low=vmin(low,t.lo);high=vmax(high,t.hi);}
 n.lo=low;n.hi=high;n.begin=a;n.end=b;int id=B.size();B.push_back(n);if(b-a<=6)return id;
 V ext=high-low;int axis=ext.y>ext.x?1:0;if(ext.z>ext.at(axis))axis=2;int m=(a+b)/2;
 nth_element(order.begin()+a,order.begin()+m,order.begin()+b,[axis](int i,int j){return T[i].cent.at(axis)<T[j].cent.at(axis);});
 int l=build(a,m),r=build(m,b);B[id].l=l;B[id].r=r;return id;}
struct Ray{V o,d,inv;Ray(V a,V b):o(a),d(b),inv{1.f/(abs(b.x)>1e-12?b.x:1e-12f),1.f/(abs(b.y)>1e-12?b.y:1e-12f),1.f/(abs(b.z)>1e-12?b.z:1e-12f)}{}};
bool boxhit(const Node&n,const Ray&r,float limit){V a=(n.lo-r.o)*r.inv,b=(n.hi-r.o)*r.inv;V lo=vmin(a,b),hi=vmax(a,b);return max(max(0.f,lo.x),max(lo.y,lo.z))<=min(min(hi.x,hi.y),min(hi.z,limit))+.0001f;}
int hit(const Ray&r,float&lim,bool any=false){int st[128],cnt=1,id=-1;st[0]=0;while(cnt){auto&n=B[st[--cnt]];if(!boxhit(n,r,lim))continue;
 if(n.l>=0){st[cnt++]=n.l;st[cnt++]=n.r;continue;}for(int j=n.begin;j<n.end;j++){int a=order[j];const auto&t=T[a];V p=cross(r.d,t.e2);float det=dot(t.e1,p);if(abs(det)<1e-8f)continue;
 V s=r.o-t.a;float u=dot(s,p)/det;if(u<0||u>1)continue;V q=cross(s,t.e1);float v=dot(r.d,q)/det;if(v<0||u+v>1)continue;float d=dot(t.e2,q)/det;
 if(d>.0009f&&d<lim){lim=d;id=a;if(any)return id;}}}return id;}
bool night=false;V sun;struct Lamp{V p;float pow;};vector<Lamp>lights;
V sky(V d){float h=sat(d.z), k=sat(h*1.9);V horizon=night?V{.48,.42,.58}:V{.98,.855,.68};V top=night?V{.115,.145,.31}:V{.235,.535,.70};
 V color=mix(horizon,top,pow(k,.57f));float z=max(.055f,d.z+.065f);float x=d.x/z*1.2f, y=d.y/z*1.15f;float a=fb(x*1.42f+17,y*1.18f+11);
 float cloud=sat((a-.49f)*7)*sat(h*16);V c=night?mix(V{.32,.30,.49},V{.65,.47,.59},sat((a-.47)*3)):mix(V{.77,.78,.78},V{1,.944,.807},sat((a-.48)*5));color=mix(color,c,cloud*.83f);
 if(night&&h>.06&&noise(x*.67+17,y*.92+11)<.53){float u=atan2(d.y,d.x)*182,v=asin(d.z)*182;if(rnd(floor(u),floor(v))>.983&&fract(u)<.38&&fract(v)<.38)color=mix(color,V{.85,.83,.76},.75);}
 return color;}
V trace(const Ray&r,int depth,int seed){
 float dist=1e5;int id=hit(r,dist);if(id<0)return sky(r.d);auto&t=T[id];V p=r.o+r.d*dist,n=t.n;if(dot(n,r.d)>0)n=n*(-1);
 V base=t.col;float x=p.x,y=p.y,z=p.z;float u=abs(n.x)>abs(n.y)?y:x;float w=abs(n.z)>.7?y:z;
 float small=fb(u*4.8f,w*4.8f);float edge=0;
 if(t.mat==1){ // brick courses wrap around the two gables
    float h=z/.117f;int row=floor(h);float hpos=u/.34f+(row%2)*.5f;float per=rnd(floor(hpos),row,(abs(n.x)>.5)?11:71);
    base=base*(.85f+.24f*per+.09f*(small-.5f));float fy=fract(h),fx=fract(hpos);if(fy<.088||fx<.035)base=mix(base,V{.51,.398,.354},.42f);
 }else if(t.mat==2){ // wood grain
    float a=fb(u*1.7+w*12,y*1.1+z*15+x*.7);base=base*(.84f+.35f*a);
 }else if(t.mat==3){ // slate
    float pitch=(z*1.32f)/.36f;float u2=y/.24f+(int(floor(pitch))%2)*.45f;
    float k=.91f+.14f*rnd(floor(u2),floor(pitch));if(fract(u2)<.09||fract(pitch)<.09)k*=.78;base=base*k;
 }else if(t.mat==4){ // clustered leaf marks
    float a=fb(x*5+y*2,z*6-y*3);float dab=fb(x*15+y*4,z*17-y*8);base=base*(.73f+.50f*a);if(dab>.58)base=mix(base,V{.57,.67,.32},.30f);else if(dab<.38)base=mix(base,V{.15,.30,.25},.27f);
 }else if(t.mat==5){ // grass and low brush
    float a=fb(x*.9,y*.9);float blade=noise(x*21,y*13);base=base*(.78+.40*a+(blade>.76?.14:0));
 }else if(t.mat==6){ // gravel, paving
    float a=noise(x*25+z*10,y*24+z*10);base=base*(.85f+.28f*a);
 }else if(t.mat==7){ // faux architectural glass blends sky and reflections
    V d=r.d-n*(2*dot(r.d,n));V s=sky(d);float streak=fb(u*2+z*1.1,z*3);if(!night)base=mix(base,s,.19f+(streak>.62?.19f:0.f));
    else base=mix(base,V{.96,.64,.30},.63f);
 }else if(t.mat==8){ // the canal reflects the same house and dock
    float a=sin(y*7.3+x*.53+sin(x*.9)*1.9),b=sin(y*15-x*.8);
    V nn=unit(V{.011f*sin(x*3+y*1.4f),.034f*a+.014f*b,1});V refl=unit(r.d-nn*(2*dot(r.d,nn)));
    V reflected=depth<1?trace(Ray(p+V{0,0,.006},refl),depth+1,seed):sky(refl);
    float fres=.44+.41*pow(1-abs(r.d.z),4);V water=night?V{.066,.15,.24}:V{.16,.35,.34};
    V c=mix(water,reflected,fres)*(.96f+.04f*a);float streak=noise(x*1.6f,y*16.f);if(streak>.77&&a>.02)c=mix(c,night?V{.55,.54,.68}:V{.67,.77,.68},.38f);return c;
 }else if(t.mat==9){return night?V{1,.83,.48}:V{1,.92,.68};}
 else if(t.mat==10){ // cells in each photovoltaic module
    float m=sin((u+z)*.8+y*1.4)*.04f+.03f; base=base+V{m*.45f,m*.65f,m};}
 else if(t.mat==11){ // glass on the car
    V d=r.d-n*(2*dot(r.d,n));base=mix(base,sky(d),night?.13:.34);}
 if(t.mat==7&&night){
    float curtain=sat((sin(u*8.2f+cos(z*1.1f)*.35f)-.22f)*1.4f);
    float blind=fract(z*8.5f)<.10f?.92f:1.f;
    return mix(base,V{.46,.37,.40},curtain*.18f)*((.94f+.1f*small)*blind);
 }
 float ns=max(0.f,dot(n,sun)),sd=160;bool sh=ns>.001&&hit(Ray(p+n*.004f,sun),sd,true)>=0;
 float occ=0;V helper=abs(n.z)<.85f?V{0,0,1}:V{1,0,0};V tangent=unit(cross(n,helper)),bit=cross(n,tangent);
 for(int a=0;a<5;a++){float angle=(a*.2f+.053f)*6.283185f;float st=(a%2==0?.87f:.60f);V d=unit(n*sqrt(1-st*st)+tangent*(st*cos(angle))+bit*(st*sin(angle)));float al=1.38f;
 (void)hit(Ray(p+n*.005f,d),al);
 occ+=max(0.f,1.f-al/1.38f);}
 occ=1-.34f*occ/5.f;float ambient=night?.53f:.76f;
 V light=night?V{.61,.67,.99}:V{.89,.948,1.025};light=light*(ambient*occ*(.91f+.09f*max(0.f,n.z)));
 if(!sh)light=light+(night?V{.32,.36,.52}:V{.48,.402,.265})*ns;
 if(night){for(const auto&l:lights){V dl=l.p-p;float sq=dot(dl,dl);if(sq>l.pow*23)continue;
 float d=sqrt(sq);V dir=dl*(1.f/max(.001f,d));float lam=max(0.f,dot(n,dir));if(lam<=0)continue;
 float limit=d-.095f;if(limit>.01&&hit(Ray(p+n*.005f,dir),limit,true)>=0)continue;
 light=light+V{1.0,.61,.27}*(lam*l.pow/(.40f+sq));}}
 V out=base*light;
 if(t.mat==11||t.mat==10||t.mat==12){V refl=r.d-n*(2*dot(r.d,n));float gl=pow(max(0.f,dot(refl,sun)),t.mat==12?22:38);if(!sh)out=out+V{1,.89,.74}*gl*(night?.12f:.55f);}
 float mist=sat((dist-21.f)/115.f)*(night?.26f:.38f);return mix(out,night?V{.34,.31,.43}:V{.76,.77,.72},mist);}
int main(int argc,char**argv){
 if(argc!=5)return 2;ifstream f(argv[1],ios::binary);int count;f.read((char*)&count,4);T.reserve(count);
 for(int i=0;i<count;i++){V a,b,c,col;int mat;f.read((char*)&a,12);f.read((char*)&b,12);f.read((char*)&c,12);f.read((char*)&col,12);f.read((char*)&mat,4);
 Tri t{a,b-a,c-a,unit(cross(b-a,c-a)),vmin(a,vmin(b,c)),vmax(a,vmax(b,c)),(a+b+c)*(1.f/3),col,mat};T.push_back(t);order.push_back(i);}
 build(0,T.size());ifstream config(argv[2]);V eye,target;float field;config>>eye.x>>eye.y>>eye.z>>target.x>>target.y>>target.z>>field;
 Lamp l;while(config>>l.p.x>>l.p.y>>l.p.z>>l.pow)lights.push_back(l);
 night=string(argv[3])=="night";sun=unit(night?V{-.62,.46,.84}:V{-.56,-.68,1.13});
 V ahead=unit(target-eye),right=unit(cross(ahead,{0,0,1})),up=cross(right,ahead);
 const int W=376,H=320;float k=tan(field*3.14159f/360);ofstream out(argv[4],ios::binary);out<<"P6\n"<<W<<" "<<H<<"\n255\n";
 for(int y=0;y<H;y++)for(int x=0;x<W;x++){V sum{};for(int s=0;s<4;s++){float px=(2*(x+(s%2)*.5f+.25f)/W-1)*k;float py=(1-2*(y+(s/2)*.5f+.25f)/H)*k*H/W;
 sum=sum+trace(Ray(eye,unit(ahead+right*px+up*py)),0,x+y*W);}sum=sum*.25f;for(float a:{sum.x,sum.y,sum.z})out.put((unsigned char)(255*sat(a)+.49f));}
}
