// Render counted PV modules into the two locked isometric camera plates.
#include <cairo.h>
#include <array>
#include <cmath>
#include <cstdio>
#include <string>
using std::array;
struct P { double x,y; };
P mix(P a,P b,double t){return {a.x+(b.x-a.x)*t,a.y+(b.y-a.y)*t};}
P offset(P a,double x,double y){return {a.x+x,a.y+y};}
using Face=array<P,4>;
P project(const Face& f,double u,double v){return mix(mix(f[0],f[1],u),mix(f[3],f[2],u),v);}
Face patch(const Face& f,double u0,double v0,double u1,double v1){
    return {project(f,u0,v0),project(f,u1,v0),project(f,u1,v1),project(f,u0,v1)};
}
Face move(Face f,double x,double y){for(auto& p:f)p=offset(p,x,y);return f;}
cairo_t* ctx;
void paint(unsigned rgb,double alpha=1){cairo_set_source_rgba(ctx,((rgb>>16)&255)/255.,((rgb>>8)&255)/255.,(rgb&255)/255.,alpha);}
template<std::size_t N> void polygon(const array<P,N>& p){
    cairo_move_to(ctx,p[0].x,p[0].y);
    for(size_t i=1;i<N;i++)cairo_line_to(ctx,p[i].x,p[i].y);
    cairo_close_path(ctx);
}
void fill(const Face& f,unsigned rgb,double alpha=1){polygon(f);paint(rgb,alpha);cairo_fill(ctx);}
void line(P a,P b,unsigned rgb,double width,double alpha=1){
    cairo_move_to(ctx,a.x,a.y);cairo_line_to(ctx,b.x,b.y);
    cairo_set_line_width(ctx,width);paint(rgb,alpha);cairo_stroke(ctx);
}
void stop(cairo_pattern_t* grad,double pos,unsigned rgb){
    cairo_pattern_add_color_stop_rgb(grad,pos,((rgb>>16)&255)/255.,((rgb>>8)&255)/255.,(rgb&255)/255.);
}
void module(Face f,bool light,int number,bool high=false){
    fill(move(f,.35,1.75),0x11141b);
    P a=project(f,.12,.04),b=project(f,.90,.96);
    auto* grad=cairo_pattern_create_linear(a.x,a.y,b.x,b.y);
    int v=number%3;
    stop(grad,0,light?0x333a4f:0x242936);
    stop(grad,.32,light?0x3a435a+v*0x010101:0x2d3345+v*0x010101);
    stop(grad,.77,light?0x313a50:0x252c3c);
    stop(grad,1,light?0x303648:0x212837);
    polygon(f);cairo_set_source(ctx,grad);cairo_fill(ctx);cairo_pattern_destroy(grad);
    for(int i=1;i<6;i++)line(project(f,i/6.,.018),project(f,i/6.,.982),0x9cacc4,.35,.23);
    for(int j=1;j<12;j++)line(project(f,.012,j/12.),project(f,.988,j/12.),0x909aad,.33,.21);
    line(project(f,.015,.50),project(f,.985,.50),0xb0b4bb,.42,.36);
    for(int i=0;i<4;i++)line(f[i],f[(i+1)%4],i<2?0x87909c:0x626976,high?.72:.96,i<2?.90:.88);
}
void rack(bool rear){
    // Face axes: gate-side to house-side, then street to canal.
    Face gravel=rear?Face{{{811,364},{588,377},{687,461},{915,447}}}
                     :Face{{{310,648},{599,597},{361,466},{110,507}}};
    auto at=[&](double u,double v,double height){
        P p=project(gravel,u,v);return offset(p,0,-height*(rear?53:66));};
    auto quad=[&](double a,double b,double v,double w,double za,double zb){
        return Face{at(a,v,za),at(b,v,za),at(b,w,zb),at(a,w,zb)};};
    cairo_save(ctx);
    if(rear){
        array<P,8> exposed{{{689,465},{689,369},{712,368},{718,359},{600,195},{1220,195},{1220,485},{689,485}}};
        polygon(exposed);cairo_clip(ctx);
    }
    const double outer=.072, inner=.915, seam=(outer+inner)/2;
    const double street=.076, canal=.915, gap=.046;
    const double depth=(canal-street-2*gap)/3, low=.10, peak=.26;
    for (int tent=0; tent<3; ++tent) {
        double start=street+tent*(depth+gap);
        Face footprint=quad(outer,inner,start,start+depth,0,0);
        for (int j=8;j>=0;--j) fill(move(footprint,2+j*.46,2+j*.42),0x251f24,.079);
    }
    int count=0;
    // Paint in depth order so the viewer-facing bank can hide the far one.
    for (int layer=0; layer<3; ++layer) {
        int tent=rear?layer:2-layer;
        double start=street+tent*(depth+gap), end=start+depth, ridge=(start+end)/2;
        for (double u:{outer,seam,inner}) {
            P top=at(u,ridge,peak);
            line(at(u,start,.04),at(u,end,.04),0x545254,1.45);
            line(at(u,ridge,.04),top,0x696c71,1.50);
            line(at(u,start,low),top,0x737985,1.35);
            line(top,at(u,end,low),0x676d74,1.35);
            for (double foot:{start,end}) {
                fill(quad(u-.011,u+.011,foot-.011,foot+.011,.028,.028),0x706e68);
                line(at(u,foot,.028),at(u,foot,low),0x5d6065,1.45);
            }
        }
        for (int pass=0; pass<2; ++pass) {
            bool canalFace=rear?(pass==1):(pass==0);
            double v0=canalFace?ridge+.002:start, v1=canalFace?end:ridge-.002;
            for (int column=0; column<2; ++column) {
                double u0=column?seam+.003:outer, u1=column?inner:seam-.003;
                module(quad(u0,u1,v0,v1,canalFace?peak:low,canalFace?low:peak),
                       !canalFace,tent*4+column+2*canalFace);
                ++count;
            }
        }
        line(at(outer,ridge,peak),at(inner,ridge,peak),0xa1a8af,1.05,.82);
    }
    cairo_restore(ctx);
    std::printf("Garage: 3 transverse tents, 2 panels per face, %d modules\n",count);
}
void opposite(){
    // Across the slope, then along the ridge from street gable to canal gable.
    Face tiles{{{407,17},{218,263},{329,373},{522,106}}};
    int count=0;
    for(int k=0;k<6;k++){
        double v=.337+k*.088;
        auto panel=patch(tiles,.093,v+.0025,.328,v+.0855);
        fill(move(panel,.8,1.55),0x14131a,.65);
        module(panel,true,k,true);count++;
    }
    std::printf("Opposite roof: %d modules in one row\n",count);
}
int main(int argc,char**argv){
    if(argc!=3)return 2;
    bool rear=std::string(argv[1])=="canal";
    auto* s=cairo_image_surface_create(CAIRO_FORMAT_ARGB32,1354*2,1161*2);
    ctx=cairo_create(s);cairo_scale(ctx,2,2);
    rack(rear);if(rear)opposite();
    auto status=cairo_surface_write_to_png(s,argv[2]);
    cairo_destroy(ctx);cairo_surface_destroy(s);return status==CAIRO_STATUS_SUCCESS?0:1;
}
