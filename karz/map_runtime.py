"""Tiled placement logic with optional artwork-aligned routes and tunnel mouths."""
import json
from dataclasses import dataclass
from math import floor, hypot, isfinite
from pathlib import Path


@dataclass
class GameMap:
    width: int
    height: int
    tile_size: int
    roles: list
    waypoints: list
    artwork: object
    routes: list = None
    tunnel_rects: list = None
    build_rects: list = None
    build_polygons: list = None

    def __post_init__(self):
        if self.routes is None:
            self.routes = [self.waypoints]

    def role_at(self, x, y):
        col, row = floor(x/self.tile_size), floor(y/self.tile_size)
        if 0 <= col < self.width and 0 <= row < self.height:
            return self.roles[row*self.width+col]
        return 0

    @staticmethod
    def _segment_hits_rect(ax, ay, bx, by, left, top, right, bottom):
        """Liang-Barsky segment/AABB intersection, including boundary contact."""
        dx, dy = bx-ax, by-ay
        low, high = 0.0, 1.0
        for p, q in ((-dx, ax-left), (dx, right-ax), (-dy, ay-top), (dy, bottom-ay)):
            if p == 0:
                if q < 0:
                    return False
                continue
            t = q/p
            if p < 0:
                low = max(low, t)
            else:
                high = min(high, t)
            if low > high:
                return False
        return True

    def has_line_of_sight(self, ax, ay, bx, by):
        s = self.tile_size
        for i, role in enumerate(self.roles):
            if role != 3:
                continue
            col, row = i % self.width, i // self.width
            if self._segment_hits_rect(ax, ay, bx, by, col*s, row*s, (col+1)*s, (row+1)*s):
                return False
        return True

    def can_target(self, tower_x, tower_y, enemy_pos, indirect=False):
        ex, ey = enemy_pos
        return self.enemy_visible(enemy_pos) and (indirect or self.has_line_of_sight(tower_x, tower_y, ex, ey))

    def enemy_visible(self, enemy_pos):
        if self.tunnel_rects is not None:
            x,y = enemy_pos
            return not any(left <= x < right and top <= y < bottom
                           for left,top,right,bottom in self.tunnel_rects)
        return self.role_at(*enemy_pos) != 4

    def can_place(self, x, y, radius=16, towers=()):
        """Check the entire circular footprint, without snapping the tower center."""
        if not all(isfinite(v) for v in (x, y, radius)) or radius <= 0:
            return False
        s = self.tile_size
        if x-radius < 0 or y-radius < 0 or x+radius > self.width*s or y+radius > self.height*s:
            return False
        if self.build_polygons is not None:
            return (any(self._circle_in_polygon(x,y,radius,p) for p in self.build_polygons)
                    and all(hypot(x-tx,y-ty) >= radius+tr for tx,ty,tr in towers))
        if self.build_rects is not None:
            # Partition the circle's bounding box at zone edges. Every intersecting
            # subrectangle must be covered, including joins between adjacent zones.
            xs=sorted({x-radius,x+radius} | {v for r in self.build_rects for v in (r[0],r[2]) if x-radius<v<x+radius})
            ys=sorted({y-radius,y+radius} | {v for r in self.build_rects for v in (r[1],r[3]) if y-radius<v<y+radius})
            for left,right in zip(xs,xs[1:]):
                for top,bottom in zip(ys,ys[1:]):
                    mx,my=(left+right)/2,(top+bottom)/2
                    if any(a<=mx<=c and b<=my<=d for a,b,c,d in self.build_rects):
                        continue
                    nx,ny=max(left,min(x,right)),max(top,min(y,bottom))
                    if (x-nx)**2+(y-ny)**2 < radius**2-1e-9:
                        return False
            return all(hypot(x-tx,y-ty) >= radius+tr for tx,ty,tr in towers)
        for row in range(max(0, floor((y-radius)/s)), min(self.height-1, floor((y+radius)/s))+1):
            for col in range(max(0, floor((x-radius)/s)), min(self.width-1, floor((x+radius)/s))+1):
                if self.roles[row*self.width+col] == 2:
                    continue
                nx = max(col*s, min(x, (col+1)*s))
                ny = max(row*s, min(y, (row+1)*s))
                if (x-nx)**2+(y-ny)**2 < radius**2-1e-9:
                    return False
        return all(hypot(x-tx, y-ty) >= radius+tr for tx, ty, tr in towers)

    def build_regions(self):
        if self.build_polygons is not None:
            return [(min(p[0] for p in points),min(p[1] for p in points),
                     max(p[0] for p in points),max(p[1] for p in points)) for points in self.build_polygons]
        if self.build_rects is not None:
            return self.build_rects
        s=self.tile_size
        return [(i%self.width*s,i//self.width*s,(i%self.width+1)*s,(i//self.width+1)*s)
                for i,r in enumerate(self.roles) if r==2]

    def build_outlines(self):
        return self.build_polygons if self.build_polygons is not None else [
            [(l,t),(r,t),(r,b),(l,b)] for l,t,r,b in self.build_regions()]

    @staticmethod
    def _circle_in_polygon(x,y,radius,points):
        inside=False
        for (ax,ay),(bx,by) in zip(points,points[1:]+points[:1]):
            if (ay>y)!=(by>y) and x < (bx-ax)*(y-ay)/(by-ay)+ax:
                inside=not inside
            dx,dy=bx-ax,by-ay
            length2=dx*dx+dy*dy
            t=max(0,min(1,((x-ax)*dx+(y-ay)*dy)/length2)) if length2 else 0
            if (x-ax-t*dx)**2+(y-ay-t*dy)**2 < radius*radius-1e-9:
                return False
        return inside


def load_map(path):
    """Call after creating a Pygame display, as required for image conversion."""
    import pytmx
    from pytmx.util_pygame import load_pygame
    tiled = load_pygame(str(Path(path)))
    if tiled.tilewidth != tiled.tileheight:
        raise ValueError('Square tiles are required.')
    role_layer = tiled.get_layer_by_name('Tile roles')
    roles = []
    for row in role_layer.data:
        for gid in row:
            properties = tiled.get_tile_properties_by_gid(gid) or {}
            roles.append({'path': 1, 'buildable': 2, 'blocker': 3, 'tunnel': 4}.get(properties.get('role'), 0))
    route = tiled.get_layer_by_name('Enemy route')
    paths = [[(point.x, point.y) for point in obj.points]
             for obj in route if obj.type == 'enemy_path']
    art_layer = tiled.get_layer_by_name('Artwork')
    art = tiled.get_tile_image_by_gid(art_layer.gid)
    if not paths or any(len(p) < 2 for p in paths) or art is None or art.get_size() != (tiled.width*tiled.tilewidth, tiled.height*tiled.tileheight):
        raise ValueError('Missing route or artwork with incorrect dimensions.')
    if not isinstance(role_layer, pytmx.TiledTileLayer):
        raise ValueError('Tile roles must be a Tiled tile layer.')
    geometry_path = Path(path).with_name('visual_geometry.json')
    geometry = json.loads(geometry_path.read_text()).get(Path(path).stem,{}) if geometry_path.exists() else {}
    paths = [[tuple(p) for p in route] for route in geometry.get('routes',paths)]
    return GameMap(tiled.width, tiled.height, tiled.tilewidth, roles, paths[0], art, paths,
                   geometry.get('tunnel_rects'),geometry.get('build_rects'),geometry.get('build_polygons'))
