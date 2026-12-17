"""Apply clearance over a second layer only to costumes worn over trousers."""
import numpy as np
from robe_base import Robe as Base


class LayeredRobe(Base):
    def pose(self,seat=None):
        super().pose(seat)
        points = np.empty(self.rest.shape,dtype='f')
        self.obj.data.vertices.foreach_get('co',points.ravel())
        # A rounded rectangle needs more room at the outer corners than on
        # either axis. Widen the diagonal regions around the leading knee.
        phase = np.arange(48)*np.pi/24
        side, fore = np.cos(phase), np.sin(phase)
        for i,ring in enumerate(points[1:],1):
            amount = min(1.,i/2)
            ring[:,0] += amount*side*(.011+.032*abs(fore))
            ring[:,1] += amount*fore*(.014+.034*abs(side))
            if seat:
                edge, height = seat
                if ring[0,2] < height+.038:
                    ring[:,1] = np.minimum(ring[:,1],edge-.019)
        if seat:
            # Add an overhang on the seat before the cloth drops down.
            edge, height = seat
            below = np.flatnonzero(points[:,0,2] < height+.038)
            if len(below) and 1 < below[0] < len(points)-1:
                j = below[0]
                rear = fore > 0
                points[j,rear,2] = height+.021
                points[j,rear,1] = points[j-1,rear,1]-.002
                # Keep the subdivision surface above the seat through the bend.
                points[j+1,rear,2] = height+.012
                points[j+1,rear,1] = np.minimum(points[j+1,rear,1],edge-.039)
        self.obj.data.vertices.foreach_set('co',points.ravel())
        self.obj.data.update()


def Robe(rig,obj):
    if any(o.name.endswith('.trousers') for o in rig.children):
        return LayeredRobe(rig,obj)
    return Base(rig,obj)
