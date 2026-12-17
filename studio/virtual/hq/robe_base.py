"""Pose-dependent envelope for CP08 lofted robes (48 vertices per ring).
In rig space use the two posed leg chains as guides. Do not skin the whole
hem to the thighs: in a seated pose it must turn down again at the knee.
"""
import math
import bpy
import numpy as np


class Robe:
    def __init__(self, rig, obj):
        self.rig, self.obj = rig, obj
        self.rest = np.array([v.co[:] for v in obj.data.vertices]).reshape(-1,48,3)
        self.hip = rig.data.bones["upperleg01.L"].head_local.z
        self.radius = np.ptp(self.rest[0,:,0])*.5
        for mod in obj.modifiers:
            if mod.type=="ARMATURE":
                mod.show_viewport = mod.show_render = False

    def pose(self, seat=None):
        bones = self.rig.pose.bones
        chains = np.array([[bones[k+"."+s].head[:] for k in ("upperleg01","lowerleg01","foot")] for s in "LR"])
        hip, knee, foot = chains.mean(axis=0)
        chains_rest = np.mean([self.rig.data.bones["upperleg01."+s].head_local[:] for s in "LR"], axis=0)
        rings = self.rest.copy()
        # Sweep horizontal cross-sections. Cover trousers even when the knees
        # have different heights; use sampled leg axes when skin is masked.
        dg = bpy.context.evaluated_depsgraph_get()
        pants = next((o for o in self.rig.children if o.name.endswith(".trousers")), None)
        if pants:
            mesh = pants.evaluated_get(dg).data
            points = np.empty((len(mesh.vertices),3),dtype="f")
            mesh.vertices.foreach_get("co",points.ravel())
            rad = .014
        else:
            t = np.linspace(0,1,35)[None,:,None]
            points = np.vstack([(chains[:,i,None,:]*(1-t)+chains[:,i+1,None,:]*t).reshape(-1,3)
                                for i in range(2)])
            rad = self.radius*.47
        phase = np.arange(48)*math.tau/48
        # A rounded rectangle stays outside both legs at wide stride.
        cx, sy = np.cos(phase), np.sin(phase)
        cx, sy = [np.sign(v)*np.abs(v)**.74 for v in (cx,sy)]
        flex = max(0.,min(1.,(hip[1]-knee[1])/max(.01,np.linalg.norm(hip-knee))))
        # A fitted panel extending above the hips (warped D13) needs its
        # full rise. A knee-only envelope cuts through the abdomen here.
        rise = self.rest[0,0,2]-self.hip
        extended = rise > .11
        top = hip[2]+rise+.094*flex
        bottom = max(.055, self.rest[-1,0,2] + (hip[2]-self.hip)*.25)
        bottom = min(bottom,top-.17)
        if seat is None:
            # Let the hem follow the trailing leg without stretching the
            # entire skirt into a stiff cone around the leading knee.
            opening = abs(chains[0,2,1]-chains[1,2,1])
            bottom += min(.054,.11*opening)

        levels = np.linspace(top,bottom,len(rings))
        margin = max(.032,abs(levels[1]-levels[0])*.98)
        sizes = []
        for z in levels:
            section = points[np.abs(points[:,2]-z)<margin]
            if not len(section):
                section = points[np.argsort(abs(points[:,2]-z))[:16]]
            x,y = section[:,:2].T
            sizes.append([max(abs(x).max()+rad,.96*self.radius),y.min()-rad,y.max()+rad])
        # Downward fall from the knee, with no discontinuous jumps where
        # the leading leg enters/leaves a slice.
        if seat is None:
            for i in range(1,len(sizes)):
                prev,cur = sizes[i-1],sizes[i]
                dz = levels[i-1]-levels[i]
                cur[1] = min(cur[1],prev[1]+.57*dz)
                cur[2] = max(cur[2],prev[2]-.49*dz)
        for i,(ring,z) in enumerate(zip(rings,levels)):
            width,front,rear = sizes[i]
            if extended and z > hip[2]-.19:
                # Preserve clearance over the full upper pelvis, even if
                # there are no visible trousers in the dependency graph.
                width = max(width,self.radius*(1.06+.11*min(1.,abs(z-top)/.25)))
                front = min(front, hip[1]-self.radius*1.02)
                rear = max(rear, hip[1]+self.radius*.78)
            if seat is not None:
                edge,height = seat
                if z < height+.045:
                    rear = min(rear,edge-.025)
            rear = max(rear,front+.09)
            u = i/(len(rings)-1)
            pleat = np.sin(10*phase+.8*u)+.29*np.sin(16*phase-2*u)
            flare = min(.024,.12*self.radius)*u
            width += flare
            if seat is None:
                front -= .5*flare
                rear += .8*flare
            ring[:,0] = cx*width
            ring[:,1] = (rear+front)*.5+sy*(rear-front)*.5
            ring[:,2] = z
            ring[:,0] += cx*pleat*(.002+.007*u)
            ring[:,1] += sy*pleat*(.002+.007*u)
            if seat is None:
                ring[:,2] += .040*u*u*opening*(-sy)

            if extended and i > 0 and z > hip[2]-.19:
                w = max(0.,1.-abs(z-top)/.35)
                ellipse = np.column_stack((np.cos(phase)*width,(rear+front)*.5+np.sin(phase)*(rear-front)*.5))
                ring[:,:2] += w*(ellipse-ring[:,:2])
            if i == 0:
                ring[:] = self.rest[0]+hip-chains_rest
                ring[:,2] += .094*flex
            elif z > hip[2]-.09 and seat is None:
                blend = max(0,1-(top-z)/.135)*(1-flex)
                ring[:,:2] += blend*(self.rest[i,:,:2]-ring[:,:2])
        # Preserve clearance when smoothing narrow, isolated sections.
        for i in range(1,len(rings)-1):
            ring = rings[i]
            middle = (rings[i-1,:,1]+rings[i+1,:,1])*.5
            ring[:,1] += np.where((middle-ring[:,1])*sy>0, .55*(middle-ring[:,1]),0)
            if seat is not None and levels[i] < seat[1]+.035:
                ring[:,1] = np.minimum(ring[:,1],seat[0]-.014)
        self.obj.data.vertices.foreach_set("co",rings.astype("f").ravel())
        self.obj.data.update()
