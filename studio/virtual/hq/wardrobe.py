"""Role-specific tailoring on CP09 meshes in their own bind space."""
from math import sin, cos, pi
import bpy
from mathutils import Matrix
from mathutils.bvhtree import BVHTree


def mesh(name, points, faces, rgb):
    data = bpy.data.meshes.new(name)
    data.from_pydata(points, [], faces)
    data.update()
    obj = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(obj)
    for p in data.polygons:
        p.use_smooth = True
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (
        *(v**2.2 for v in rgb), 1)
    data.materials.append(mat)
    obj['qa_rgb'] = rgb
    return obj


def surface(name, u, v, point, rgb, loop=True):
    points = [point(i/u,j/v) for j in range(v+1) for i in range(u+1)]
    faces = []
    for j in range(v):
        for i in range(u):
            a = j*(u+1)+i
            b = a+1 if not loop or i+1<u else j*(u+1)
            faces.append((a,b,b+u+1,a+u+1))
    return mesh(name,points,faces,rgb)


def attach(rig,obj):
    head = rig.pose.bones['head']
    obj.parent = rig
    obj.parent_type = 'BONE'
    obj.parent_bone = 'head'
    obj.matrix_parent_inverse = (head.matrix @ Matrix.Translation((0,head.length,0))).inverted()


def uniform(rig,cid):
    shirt = bpy.data.objects[cid+'.shirt']
    tree = BVHTree.FromPolygons([v.co for v in shirt.data.vertices],
                               [p.vertices[:] for p in shirt.data.polygons])
    neck = rig.data.bones['neck01'].head_local.z
    for side in (-1,1):
        for idx,(top,width,height,color) in enumerate((
                (.140,.108,.105,(.32,.32,.205)),(.137,.112,.032,(.445,.43,.26)),
                (.115,.073,.011,(.85,.65,.29) if side>0 else (.24,.245,.17)))):
            bind = []
            def panel(u,v):
                x = side*.111+width*(u-.5)
                z = neck-top-height*(1-v)*(1-.25*abs(u-.5))
                pos,_,fi,_ = tree.ray_cast((x,-1,z),(0,1,0))
                weights = {}
                for i in shirt.data.polygons[fi].vertices:
                    vert = shirt.data.vertices[i]
                    for g in vert.groups:
                        name = shirt.vertex_groups[g.group].name
                        weights[name] = weights.get(name,0)+g.weight/max((vert.co-pos).length,.00001)
                bind.append(weights)
                return (x,pos.y-.0025-idx*.0016,z)
            part = surface(cid+'.pocket',12,9,panel,color,False)
            part.parent = rig
            for i,weights in enumerate(bind):
                for name,w in weights.items():
                    g = part.vertex_groups.get(name) or part.vertex_groups.new(name=name)
                    g.add([i],w/sum(weights.values()),'REPLACE')
            part.modifiers.new('Drape','ARMATURE').object = rig
            part.modifiers.new('Edge','SOLIDIFY').thickness = .0012


def tailor(rig,cid,spec):
    eye = rig.data.bones['eye.L'].head_local
    if cid=='C09':
        uniform(rig,cid)
    if cid=='C10':
        obj = bpy.data.objects[cid+'.female_elegantsuit01']
        neck = rig.data.bones['neck01'].head_local.z
        for v in obj.data.vertices:
            x,y,z = v.co
            w = max(0,1-abs(neck-.105-z)/.17)*max(0,1-abs(x)/.18)
            if y<-.06:
                v.co.y -= .022*w
        obj.data.update()
    if cid in ('D04','D11'):
        obj = bpy.data.objects[cid+'.khan_van']
        for i in range(-2,3):
            def ring(u,v):
                a,b = u*2*pi,v*2*pi
                r = (.094 if cid=='D04' else .104)-.0013*i*i+.003*cos(b)
                return (r*cos(a),r*sin(a),.008*i+.004*sin(b)+.0017*cos(4*a+i))
            color = ((.87,.63,.29) if i==-1 else
                     (.64,.083,.079) if cid=='D04' else (.146,.144,.172))
            edge = surface(cid+'.silk',88,10,ring,color)
            edge.parent = obj
    if cid=='D14':
        for side in (-1,1):
            horn = bpy.data.objects[cid+'.horn'+str(side)]
            def tip(u,v):
                a = u*2*pi
                r = (.023*(1-v)**.84+.00025)*(1+.064*sin(28*pi*v))
                return (r*cos(a)+side*.013*v*v,r*sin(a)+.044*v*v,.141*v-.065)
            obj = surface(cid+'.keratin',36,116,tip,(.29,.214,.154))
            obj.parent = horn
            horn.hide_render = horn.hide_viewport = True
    if cid=='D08':
        # An unbroken blank face is required even in the open-vowel stress test.
        def blank(u,v):
            a = u*2*pi
            s = (v-.5)*pi
            return (.071*cos(s)*cos(a),eye.y+.039+.072*cos(s)*sin(a),eye.z-.014+.104*sin(s))
        cover = surface(cid+'.porcelain',80,60,blank,(.82,.806,.80))
        attach(rig,cover)
    if cid=='D02':
        for i in range(21):
            def lock(u,v):
                a = u*2*pi
                r = .00087*(1-v**3)+.00006
                return (-.016-i*.0014-.012*sin(v*6+i*.02)+r*cos(a),
                        eye.y-.009-.019*sin(pi*v)+.045*(1-v)**6+r*sin(a)-.001*cos(i),
                        eye.z+.097-v*(.205+.03*sin(.76*i)))
            strand = surface(cid+'.lock',6,32,lock,(.08,.052,.04))
            attach(rig,strand)
