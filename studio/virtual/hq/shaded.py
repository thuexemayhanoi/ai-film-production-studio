"""Offscreen material review with evaluated Blender geometry, packed UV islands
and reusable OpenGL buffers. Raster preview, not an emulation of Cycles."""
from pathlib import Path
import bpy
import moderngl
import numpy as np
from PIL import Image
from mathutils import Matrix, Vector

VERT = """#version 330
uniform mat4 model, view;
in vec3 pos, norm;
in vec2 uv;
out vec3 N, P;
out vec2 tc;
void main() {
    N=mat3(model)*norm;
    vec4 world=model*vec4(pos,1);
    P=world.xyz; tc=uv;
    gl_Position=view*world;
}"""
FRAG = """#version 330
uniform vec3 direction, diff, target;
uniform int kind;
uniform sampler2D tex;
in vec3 N, P;
in vec2 tc;
out vec4 color;
void main() {
    vec3 n=normalize(N);
    if(dot(n,direction)<0.) n=-n;
    vec3 light=normalize(vec3(-.63,-.8,1.0));
    float wrap=clamp((dot(n,light)+.27)/1.27,0.,1.);
    float back=clamp(dot(n,normalize(vec3(.6,.48,.4))),0.,1.);
    float rim=pow(1.-clamp(dot(n,direction),0.,1.),2.0);
    vec3 a=diff;
    vec4 tx=texture(tex,tc);
    float shine=pow(max(0.,dot(normalize(light+direction),n)),25.);
    vec3 gloss=vec3(.034)*shine;
    if(kind==1) {
        vec2 cell=abs(fract(P.xy*2.)-.5);
        vec3 g=mix(vec3(.235,.275,.327),vec3(.32,.37,.43),smoothstep(.489,.5,max(cell.x,cell.y)));
        vec2 v=P.xy-target.xy;
        float shadow=exp(-dot(v,v)*17.);
        color=vec4(g*(1.-.49*shadow),1.);
        return;
    }
    if(kind==2) {
        a=tx.rgb*diff;
        gloss*=1.32;
    }
    if(kind==3) {
        if(tx.a<.43) discard;
        a=tx.rgb*diff;
    }
    if(kind==4) {
        if(tx.a<.30) discard;
        a=diff*(.67+1.3*tx.r);
        gloss*=.97;
    }
    if(kind==5) {
        if(tx.a<.40) discard;
        a=tx.rgb*diff;
        gloss=vec3(.74)*pow(max(0.,dot(normalize(light*.55+direction),n)),210.);
    }
    if(kind==6) {
        a=diff*(.84+.22*tx.r);
    }
    if(kind==7) {
        a=vec3(.012,.016,.026);
        gloss=vec3(0.);
    }
    vec3 fill=vec3(.53,.58,.68);
    vec3 lit=a*(fill+vec3(.6,.535,.475)*wrap);
    lit+=back*(.13+.34*rim)*vec3(.73,.83,1.);
    color=vec4(lit+gloss,1.);
}"""


def diffuse(tree):
    if tree:
        for n in tree.nodes:
            if n.type=="TEX_IMAGE" and n.image and "diffuse" in n.name.lower():
                return n.image
            if n.type=="GROUP":
                im=diffuse(n.node_tree)
                if im:
                    return im


class Studio:
    def __init__(self,size,spec,aid):
        self.size,self.spec,self.aid=size,spec,aid
        self.gl=moderngl.create_standalone_context(backend="egl")
        self.fbo=self.gl.simple_framebuffer((size,size))
        self.fbo.use()
        self.gl.enable(moderngl.DEPTH_TEST)
        self.program=self.gl.program(vertex_shader=VERT,fragment_shader=FRAG)
        self.cache={}
        self.white=self.gl.texture((1,1),4,bytes([255]*4))

    def begin(self,at,direction,height):
        self.fbo.clear(.117,.155,.21,1)
        d=Vector(direction).normalized()
        eye=Vector(at)+d*4
        camera=Matrix.LocRotScale(eye,(Vector(at)-eye).to_track_quat("-Z","Y"),None)
        proj=Matrix.Diagonal((2/height,2/height,-.1,1.))
        self.program["view"].write(np.array(proj@camera.inverted(),dtype="f").T.copy())
        self.program["direction"].value=tuple(d)
        self.program["target"].value=at

    def prepare(self,o):
        mesh=o.data
        mat=o.active_material
        name=o.name.split('.',1)[-1]
        img=diffuse(mat.node_tree) if mat else None
        texture=self.white
        kind=0
        rgb=None
        fx=self.spec.get("fx",{})
        if name=="grid":
            kind=1
        elif fx.get('shadow') and o.name.startswith(self.aid+'.'):
            kind=7
        elif name=="body":
            kind=2
            rgb=(1,.955,.92)
            if fx.get('skin_tint'):
                rgb=tuple(np.array(fx['skin_tint'])*[1.22,1.51,1.69])
            if self.spec.get('skin_tone')=='tan':
                rgb=tuple(np.array(rgb)*.92)
        elif name==self.spec.get("hair"):
            kind=4
        elif name.startswith('eyebrow') or name.startswith('eyelash'):
            kind=3
            rgb=(.6,.55,.52)
        elif "poly" in name:
            kind=5
            rgb=(.89,.9,.94)
            if fx.get("eye")=='black':
                rgb=(.056,)*3
            if fx.get("eye")=='white':
                rgb=(1.8,1.85,2.)
        elif name.startswith('teeth') or name.startswith('tongue'):
            kind=3
        elif name in ('shirt','skirt','trousers'):
            kind=6
            img=next((n.image for n in mat.node_tree.nodes if n.type=="TEX_IMAGE"),None)
        elif name=='non_la':
            rgb=(.80,.67,.48)
        elif name.startswith('khan_van'):
            rgb=(.59,.06,.072)
        elif name.startswith('button'):
            rgb=(.33,.26,.21)
        elif name.startswith('shoes') or 'suit' in name:
            kind=3
            rgb=(1,1,1)
        elif 'qa_rgb' in o:
            rgb=tuple(o['qa_rgb'])
        tris=np.empty(len(mesh.loop_triangles)*3,dtype='i')
        if img and kind and mesh.uv_layers:
            fp=Path(bpy.path.abspath(img.filepath))
            with Image.open(fp) as im:
                im=im.convert('RGBA').transpose(Image.Transpose.FLIP_TOP_BOTTOM)
                im.thumbnail((2048,2048))
                texture=self.gl.texture(im.size,4,im.tobytes())
                texture.build_mipmaps()
            # Distinct vertices across UV seams. Normals remain per mesh point.
            uv=np.empty((len(mesh.loops),2),'f')
            mesh.uv_layers.active.data.foreach_get('uv',uv.ravel())
            points=np.empty(len(uv),'i')
            mesh.loops.foreach_get('vertex_index',points)
            key=np.empty((len(uv),3),'i')
            key[:,0]=points
            key[:,1:]=(uv*1e6).round().astype('i')
            _,keep,remap=np.unique(key,axis=0,return_index=True,return_inverse=True)
            mesh.loop_triangles.foreach_get('loops',tris)
            tris=remap.ravel()[tris].astype('i')
            uv,points=uv[keep],points[keep]
        else:
            mesh.loop_triangles.foreach_get("vertices",tris)
            points=slice(None)
            uv=np.zeros((len(mesh.vertices),2),'f')
        idx=self.gl.buffer(tris)
        texcoords=self.gl.buffer(uv)
        buf=self.gl.buffer(reserve=len(uv)*24)
        vao=self.gl.vertex_array(self.program,[(buf,"3f 3f","pos","norm"),(texcoords,"2f","uv")],idx)
        return vao,buf,points,texture,kind,rgb,idx,texcoords

    def draw(self,o,rgb):
        me=o.data
        if not me.vertices or not me.polygons:
            return
        if o.name not in self.cache:
            self.cache[o.name]=self.prepare(o)
        vao,buf,points,tex,kind,base,_,_=self.cache[o.name]
        pos=np.empty((len(me.vertices),3),'f')
        norm=np.empty_like(pos)
        me.vertices.foreach_get("co",pos.ravel())
        me.vertices.foreach_get("normal",norm.ravel())
        buf.write(np.concatenate([pos,norm],axis=1)[points])
        self.program["model"].write(np.array(o.matrix_world,dtype="f").T.copy())
        self.program["diff"].value=base if base is not None else rgb
        self.program["kind"].value=kind
        tex.use(0)
        vao.render()
        return pos

    def frame(self):
        return Image.frombytes("RGB",(self.size,self.size),self.fbo.read(components=3)).transpose(Image.Transpose.FLIP_TOP_BOTTOM)
