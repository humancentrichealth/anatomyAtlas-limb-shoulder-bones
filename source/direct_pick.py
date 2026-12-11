# Copyright (c) 2026 Timothy Charles Holborn
# CC BY-NC-ND 4.0 https://creativecommons.org/licenses/by-nc-nd/4.0/
"""Reproduce the native 56-grid sagittal tetrahedral cavity cap and compare to exact mesh."""
from collections import defaultdict
from functools import lru_cache
from itertools import combinations
from math import atan2,floor,hypot
from struct import unpack_from
import json
import native_pipeline as n
from physical import RIGHTS,surface
from marrow import QUAL,SOURCE,ROOT

CORNERS=((0,0,0),(1,0,0),(1,1,0),(0,1,0),(0,0,1),(1,0,1),(1,1,1),(0,1,1))
TETS=((0,1,2,6),(0,2,3,6),(0,3,7,6),(0,7,4,6),(0,4,5,6),(0,5,1,6))

def cap_vertices(polygon):
    output=[]
    for a,b in zip(polygon,polygon[1:]+polygon[:1]):
        if a[2]>=0:
            output.append(a[:2])
        if a[2]*b[2]<0:
            t=a[2]/(a[2]-b[2])
            output.append(tuple(x+(y-x)*t for x,y in zip(a[:2],b[:2])))
    return output

def inside(polygon,p):
    x,y=p
    count=sum((a[1]>y)!=(b[1]>y) and x<(b[0]-a[0])*(y-a[1])/(b[1]-a[1])+a[0]
              for a,b in zip(polygon,polygon[1:]+polygon[:1]))
    return bool(count%2)

def dist_to_boundary(polygon,point):
    best=float("inf")
    for a,b in zip(polygon,polygon[1:]+polygon[:1]):
        vx,vy=b[0]-a[0],b[1]-a[1]
        denom=vx*vx+vy*vy
        t=0 if denom==0 else max(0,min(1,((point[0]-a[0])*vx+(point[1]-a[1])*vy)/denom))
        best=min(best,hypot(point[0]-(a[0]+t*vx),point[1]-(a[1]+t*vy)))
    return best

def raster(leaf,raw,descriptor):
    key,abcd=QUAL
    dx=-abcd[3]
    dims,step,level,at,_=n.decode_field(raw)
    assert level==0 and dims==(56,56,56)
    values=lru_cache(maxsize=None)(at)
    origin=unpack_from("<3f",raw.read_bytes(),12)
    slab=floor((dx-origin[0])/step[0])
    col_frac=(dx-(origin[0]+slab*step[0]))/step[0]
    assert 0<col_frac<1
    nodes=[]
    sets=[]
    opens=[]
    spans={}
    def root(i):
        while sets[i]!=i:
            sets[i]=sets[sets[i]]
            i=sets[i]
        return i
    def link(a,b):
        a,b=root(a),root(b)
        if a!=b:
            sets[b]=a
            opens[a]=opens[a] or opens[b]
    def boundary(edge_endpoints):
        return any(all(node[axis]==end for edge in edge_endpoints for node in edge) for axis in (1,2)
                   for end in (0,dims[axis]-1))
    negative_tissue=0
    for y in range(dims[1]-1):
        for z in range(dims[2]-1):
            corners=[(slab+dx,y+dy,z+dz) for dx,dy,dz in CORNERS]
            for tet in TETS:
                sample=[]
                for a,b in combinations(sorted(corners[i] for i in tet),2):
                    if a[0]==b[0]:
                        continue
                    py=origin[1]+(a[1]+(b[1]-a[1])*col_frac)*step[1]
                    pz=origin[2]+(a[2]+(b[2]-a[2])*col_frac)*step[2]
                    v=values(a)+(values(b)-values(a))*col_frac
                    sample.append((py,pz,v,(a,b)))
                if len(sample)<3:
                    continue
                ymid=sum(s[0] for s in sample)/len(sample)
                zmid=sum(s[1] for s in sample)/len(sample)
                sample.sort(key=lambda s:atan2(s[1]-zmid,s[0]-ymid))
                if any(s[2]<0 for s in sample):
                    wall=cap_vertices([(s[0],s[1],-s[2],s[3]) for s in sample])
                    negative_tissue+=len(wall)-2
                if not any(s[2]>0 for s in sample):
                    continue
                i=len(nodes)
                nodes.append(sample)
                sets.append(i)
                opens.append(False)
                for a,b in zip(sample,sample[1:]+sample[:1]):
                    if a[2]<=0 and b[2]<=0:
                        continue
                    ei,ej=tuple(sorted((a[3],b[3])))
                    prev=spans.get((ei,ej))
                    spans[ei,ej]=i
                    if prev is not None:
                        link(i,prev)
                    if boundary((ei,ej)) or (a[2]>0 and boundary((a[3],a[3]))):
                        opens[root(i)]=True
    components=defaultdict(list)
    for i,patch in enumerate(nodes):
        head=root(i)
        if opens[head]:
            continue
        pol=cap_vertices(patch)
        if len(pol)>=3:
            components[head].extend((pol[0],pol[j],pol[j+1]) for j in range(1,len(pol)-1))
    geom=n.cut_contours(surface(leaf),abcd,True,True)
    assert geom["openVertices"]==0 and len(geom["cavities"])==1,geom
    exact=geom["cavities"][0]
    poly=[tuple(coord) for coord in exact["polygonOnPlaneM"]]
    declared=json.loads(descriptor.read_bytes())
    total=sum(len(g) for g in components.values())
    assert declared["lumen_triangles"]==total,(declared["lumen_triangles"],total)
    assert declared["cut_wall_triangles"]==negative_tissue,(declared["cut_wall_triangles"],negative_tissue)
    assert len(components)==1,len(components)
    fully_inside=0
    inside_centroids=0
    max_excess=0
    signed=[]
    for group in components.values():
        for triangle in group:
            centroid=tuple(sum(p[i] for p in triangle)/3 for i in range(2))
            inside_centroids+=inside(poly,centroid)
            fully_inside+=all(inside(poly,p) for p in triangle)
            if not inside(poly,centroid):
                max_excess=max(max_excess,dist_to_boundary(poly,centroid))
            signed.append(triangle)
    assert fully_inside>=350 and max_excess<max(step), (fully_inside,inside_centroids,max_excess)
    return {**RIGHTS,"modelMetres":True,"registeredSource":n.pin(leaf),"signedField":n.pin(raw),"nativeDescriptor":n.pin(descriptor),
            "sectionKey":key,"planeABCDMetres":abcd,"transferFromExactRosterSagittalMetres":.0228,
            "nativeClosedRegionCount":len(components),"nativeFullPrimaryRegion2Triangles":total,
            "replayedWallTriangles":negative_tissue,"exactSourceClosedContourCount":1,
            "exactMedullaryContourAreaMm2":exact["areaMm2"],"exactContourCentroidM":exact["centroidM"],
            "trianglesWithAllVerticesStrictlyInsideNativeAnatomicalContour":fully_inside,
            "trianglesWithCentroidStrictlyInsideNativeAnatomicalContour":inside_centroids,
            "maximumCentroidOverrunAtRasterizedContourM":max_excess,"cellStepM":step,
            "trueRegionDisposition":"One positive 56-grid closed component corresponds to the one exact anatomical contour. The conservative all-vertex interior subset independently exceeds the threshold. The native cap also contains the usual small subvoxel contour approximation at its boundary.",
            "primaryMedullaryOccupancy":"osteological-medullary-canal-in-vivo-marrow-occupied"}

if __name__=="__main__":
    early=ROOT/"native/primary-marrow-trials/export/direct-primary"/(QUAL[0]+".json")
    report=raster(SOURCE,SOURCE.with_suffix(".sdfb"),early)
    n.write_json(ROOT/"early-direct-primary-cut-check.json",report)
    print({k:report[k] for k in ("nativeFullPrimaryRegion2Triangles","nativeClosedRegionCount","trianglesWithAllVerticesStrictlyInsideNativeAnatomicalContour","maximumCentroidOverrunAtRasterizedContourM")},flush=True)
