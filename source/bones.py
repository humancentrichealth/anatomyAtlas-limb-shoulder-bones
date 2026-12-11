# Copyright (c) 2026 Timothy Charles Holborn
# CC BY-NC-ND 4.0 https://creativecommons.org/licenses/by-nc-nd/4.0/
"""Regional adult right scapula, clavicle and humerus station lofts in millimetres."""
from math import atan2,cos,exp,pi,sin,sqrt

def bump(value,width):
    return exp(-(value/width)**2)

def angle(theta,centre,width):
    return bump(atan2(sin(theta-centre),cos(theta-centre)),width)

def spline(values,count=2):
    """Densify authored landmarks by monotone-in-axial-coordinate linear registration."""
    result=[]
    for a,b in zip(values,values[1:]):
        for step in range(count):
            result.append(tuple(x+(y-x)*step/count for x,y in zip(a,b)))
    return result+[values[-1]]

def humerus(inner=False, count=64):
    # Y, X centre, Z centre, X radius, Z radius. Inferior to superior in the right shoulder frame.
    exterior=(
      (-204,39,-.8,15.6,9.2),(-202,39,-.4,21.4,13.5),(-197,40,.1,26.9,16.1),
      (-192,40,.4,27.8,16.8),(-186,41,.8,25.4,14.5),(-178,42,.9,20.6,12.8),
      (-168,43,.8,16.3,11.8),(-151,43,.7,14.5,11.5),(-132,44,.8,13.2,11.4),
      (-111,45,.9,12.3,11.2),(-89,45,1.2,12.1,11.4),(-64,45,1.9,12.5,11.9),
      (-44,45,2.6,13.5,12.5),(-27,46,3.1,15.4,13.4),(-12,47,3.7,15.7,14.4),
      (7,48,4.2,15.3,15.6),(24,48,4.3,16.6,17.1),(42,49,4.5,17.4,18.1),
      (56,49,3.9,18.7,19.1),(66,48.2,3.6,21.1,21.0),(74,47.5,3.4,22.1,22.9),
      (81,46.4,2.5,21.2,22.2),(88,45.3,1.8,17.4,17.8),
      (94,43.8,1.4,11.3,11.5),(97.7,43.2,1.1,3.0,2.8),
    )
    medulla=(
      (-187,40,.2,3.4,3.1),(-182,41,.5,9.2,6.4),(-172,42,.7,10.5,7.5),
      (-156,43,.6,9.0,7.15),(-130,44,.8,7.55,6.9),(-103,45,1,7.15,6.55),
      (-77,45,1.6,7.35,6.6),(-50,45,2.5,7.6,6.95),(-25,46,3.1,8.7,7.2),
      (0,47.5,3.9,8.75,7.85),(27,48.3,4.4,9.9,8.8),(48,48.7,4.3,10.55,8.7),
      (60,48.5,3.9,8.15,7.0),(67,48.1,3.8,3.5,3.05),
    )
    result=[]
    for y,x,z,rx,rz in spline(medulla if inner else exterior):
        ring=[]
        for j in range(count):
            t=2*pi*(j+.211)/count
            asymmetric=1+.046*cos(3*t-.1)+.035*cos(2*t+.33)
            ax=rx*cos(t)*asymmetric
            ap=rz*sin(t)*asymmetric
            ordinate=y
            if not inner:
                # Anterior intertubercular groove flanked by greater/lesser tubercles.
                groove=5.4*bump(y-64,19)*angle(t,1.53,.20)
                crests=bump(y-69,14)*(3.2*angle(t,.88,.36)+2.8*angle(t,2.02,.35))
                ap+=(crests-groove)*max(0,sin(t))
                ax+=3.7*bump(y+20,22)*angle(t,.24,.39)
                # Posterior olecranon fossa is a shallow surface recess, with an intact cortex.
                ap+=5.1*bump(y+183,9.8)*angle(t,-1.70,.64)
                # Distal lateral capitulum and medial trochlear spool are modeled as articular lobes.
                distal=bump(y+200,10)
                ap+=distal*(4.9*angle(t,.64,.42)+3.0*angle(t,2.39,.43)-2.2*angle(t,1.57,.25))
                ordinate-=distal*2.4*(angle(t,2.57,.35)+.82*angle(t,.26,.41))
            ring.append(((x+ax)*.001,ordinate*.001,(z+ap)*.001))
        result.append(ring[::-1] if inner else ring)
    return result

def scapula(count=80):
    # X, inferior and superior blade borders, AP datum and cross-section wall depth.
    # Between X 23 and 30 the glenoid-bearing lateral border ends while the upper arch continues.
    raw=(
       (-126,4,42,-27,1.0),(-123,-11,56,-26.4,2.0),(-119,-26,64,-25.9,3.3),
       (-113,-46,71,-25.7,4.1),(-106,-61,76,-25.3,4.8),(-97,-66,81,-24.2,5.15),
       (-86,-62,85,-23.0,5.2),(-72,-51,88,-21.9,5.15),(-56,-32,91,-20.8,5.3),
       (-41,-11,95,-18.8,5.8),(-27,6,102,-16.7,6.5),(-15,29,111,-13.8,8.3),
       (-7,45,116,-10.7,10.2),(0,58,119,-8.0,12.6),(6,65,119,-6.1,14.0),
       (12,67,118,-5.3,14.8),(17,70,116,-4.4,13.7),(22,72,115,-4.9,11.3),
       (24,77,115,-6.7,9.1),(25,89,115,-8.3,7.2),(27,101,116,-7.2,6.5),
       (29,104,117,-5.9,7.1),(35,105,117,-3.7,8.0),(42,106,116,-1.5,7.7),
       (48,106.5,115.1,1.1,6.9),(53,107.4,114.7,3.4,6.0),(55,108.6,113.8,4.9,3.9),
       (56.5,110.0,113.0,5.4,2.4),
    )
    rings=[]
    for x,ylo,yhi,z,rz in spline(raw):
        yc=(ylo+yhi)/2
        radius=(yhi-ylo)/2
        ring=[]
        for j in range(count):
            t=-2*pi*(j+.169)/count
            y=yc+radius*cos(t)
            h=sin(t)
            lateral=max(0,min(1,(x+25)/45))
            front=rz
            back=rz
            # Broad blade is shallow, with distinct infra/supraspinous basins separated by bone spine.
            y_spine=47+.48*(x+102)
            spine=(7.1+6.5*lateral)*bump(y-y_spine,6.0)*bump(x+35,67)
            back+=spine
            front-=1.7*bump(y-(yc-6),.49*radius)*bump(x+72,48)
            back-=1.5*bump(y-(yc-15),.52*radius)*bump(x+75,39)
            # Native anterior coracoid root and hook at the superior glenoid border.
            front+=31.5*bump(x-6.2,11.2)*bump(y-(106.5+0.27*x),7.6)
            # Shape the narrow lateral facet as a mildly recessed dish facing humeral head.
            facet=2.65*bump(x-22.8,3.9)*bump(y-83,11.6)*bump(z+4.5+rz*h,11.8)
            crest=x-facet
            ring.append((crest*.001,y*.001,(z+(front if h>=0 else back)*h)*.001))
        rings.append(ring)
    return rings

def clavicle(count=56):
    # Medial sternal boss, S-shaft and tapered flattened acromial end.
    stations=(
       (-139,125,35,5.5,7.1),(-136,126,34,8.6,9.2),(-130,127.4,34.6,9.4,9.5),
       (-120,130,37,8.2,8.1),(-108,132,39.5,7.1,7.0),(-94,132.8,40.0,6.8,6.5),
       (-78,132,37.2,6.5,6.5),(-63,130.8,32,6.2,6.1),(-49,129.5,24,6.0,5.9),
       (-36,128.1,17.5,5.6,6.0),(-24,126.6,11.7,5.3,6.5),(-12,124.7,9.6,5.3,7.1),
       (0,123.7,8.3,5.1,7.85),(10,123.1,6.7,5.0,8.1),(18,122.8,5.4,4.0,6.3),
       (22,122.6,5.1,2.8,4.7),
    )
    rings=[]
    for x,y,z,ry,rz in spline(stations):
        ring=[]
        for j in range(count):
            t=-2*pi*(j+.213)/count
            y0=y+ry*cos(t)
            z0=z+rz*sin(t)
            y0-=2.15*bump(x-1,11)*angle(t,3.51,.40)
            ring.append((x*.001,y0*.001,z0*.001))
        rings.append(ring)
    return rings
