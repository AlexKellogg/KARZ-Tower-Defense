"""Small top-down car sprites drawn at display resolution, facing along the road."""
from functools import lru_cache
from math import atan2, degrees
import pygame


@lru_cache(maxsize=24)
def sprite(kind, color, scale):
    boss = kind in ('hauler','overdrive','siege')
    length = 28 if kind == 'heavy' else 23
    s = pygame.Surface((round((54 if boss else 36)*scale),round((40 if boss else 24)*scale)),pygame.SRCALPHA)
    def rect(color,box,radius=2):
        pygame.draw.rect(s,color,tuple(round(v*scale) for v in box),border_radius=max(1,round(radius*scale)))
    if boss:
        for x in (8,35):
            for y in (1,27):
                rect((12,15,19),(x,y,12,12),4)
                for dx in (2,6,10):rect((61,65,72),(x+dx,y+2,1,8),0)
        rect((28,28,32),(4,9,46,22),5)
        rect(color,(6,10,42,20),4)
        rect((90,85,79),(8,13,13,14),2)
        rect((35,64,82),(28,12,9,16),2)
        rect((225,217,182),(23,11,3,18),1)
        rect((255,239,165),(45,12,3,5),1)
        rect((255,239,165),(45,23,3,5),1)
        rect((130,134,140),(49,12,3,16),1)
        return s
    left=(36-length)/2
    rect((18,21,26),(left+3,3,5,18))
    rect((18,21,26),(left+length-8,3,5,18))
    rect((25,25,30),(left,5,length,14),4)
    rect(color,(left+1,6,length-2,12),3)
    rect((30,56,72),(17,7,5,10))
    rect((64,91,104),(9,8,4,8))
    rect((255,238,174),(left+length-3,7,2,3),1)
    rect((255,238,174),(left+length-3,14,2,3),1)
    if kind == 'runner':
        rect((215,237,255),(left+1,11,length-3,2),1)
    if kind == 'heavy':
        rect((99,90,112),(10,8,6,8),1)
    return s


def draw_car(surface, enemy, scale):
    heading=getattr(enemy,'heading',(1,0))
    color=(110,225,245) if getattr(enemy,'slow_remaining',0)>0 else getattr(enemy,'color',(224,75,57))
    art=sprite(getattr(enemy,'car_type','standard'),color,scale)
    art=pygame.transform.rotate(art,-degrees(atan2(heading[1],heading[0])))
    x,y=enemy.pos
    surface.blit(art,art.get_rect(center=(round(x*scale),round(y*scale))))
    if getattr(enemy,'car_type','') == 'overdrive' and enemy.age % 8 >= 5:
        warning = (255,224,80) if enemy.age % 8 < 6 else (255,103,45)
        pygame.draw.circle(surface,warning,(round(x*scale),round(y*scale)),round(29*scale),max(1,round(2*scale)))
