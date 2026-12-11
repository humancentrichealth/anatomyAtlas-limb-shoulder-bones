# Copyright (c) 2026 Timothy Charles Holborn
# CC BY-NC-ND 4.0 https://creativecommons.org/licenses/by-nc-nd/4.0/
"""Measure actual native bone topology, proximal interfaces, and signed cavities."""
from collections import deque
from functools import lru_cache
from itertools import product
from struct import unpack_from
from math import dist
from pathlib import Path
import json

import native_pipeline as n
from author import ASSET,CAVITIES,MEDULLARY_SECTIONS,PLANES,ROOT,SLUG
from crossings import surface_pair_screen

RIGHTS={"copyright":n.RIGHTS,"license":n.LICENSE,"licenseIri":n.LICENSE_IRI}
DIRECTIONS=((1,0,0),(0,1,0),(0,0,1),(1,1,0),(1,0,1),(0,1,1),(1,1,1))
NEIGHBORS=(*DIRECTIONS,*(tuple(-q for q in d) for d in DIRECTIONS))

def output(case):
    return ROOT/"native"/("primary-fixed" if case=="primary" else case)/"export"

def points(path):
    quantized,faces,lo,hi=n.mesh_sections(path)
    xyz=[tuple(a+(b-a)*q/65535 for q,a,b in zip(vertex,lo,hi)) for vertex in quantized]
    return xyz,faces

def surface(path):
    xyz,faces=points(path)
    return [tuple(xyz[i] for i in f) for f in faces]

def crossings(path):
    v,f=points(path)
    return surface_pair_screen(v,f)

def ray_axis(surface,axis,u,v):
    """Intersections of an orthographic axis line with native triangles."""
    i,j=(a for a in range(3) if a!=axis)
    hit=[]
    for A,B,C in surface:
        if not (min(A[i],B[i],C[i])<=u<=max(A[i],B[i],C[i]) and min(A[j],B[j],C[j])<=v<=max(A[j],B[j],C[j])):
            continue
        s=(B[i]-A[i],B[j]-A[j])
        t=(C[i]-A[i],C[j]-A[j])
        w=(u-A[i],v-A[j])
        det=s[0]*t[1]-s[1]*t[0]
        if abs(det)<1e-13:
            continue
        a=(w[0]*t[1]-w[1]*t[0])/det
        b=(s[0]*w[1]-s[1]*w[0])/det
        if a>=-1e-8 and b>=-1e-8 and a+b<=1+1e-8:
            hit.append(A[axis]+a*(B[axis]-A[axis])+b*(C[axis]-A[axis]))
    return sorted(set(round(x,8) for x in hit))

def bone_interface(folder):
    hum=surface(folder/"humerus.10d")
    sca=surface(folder/"scapula.10d")
    cla=surface(folder/"clavicle.10d")
    report={}
    regions=(("glenohumeral",0,sca,hum,product((.0737,.0773,.0811,.0853,.0897),(-.0073,-.0031,.0003,.0043,.0081))),
             ("acromioclavicular",1,sca,cla,product((.0153,.0181,.0204,.0213),(-.0052,-.0029,.0004,.0039,.0068,.0095,.0121))),
             ("subacromial-superior-inferior",1,hum,sca,product((.0355,.0391,.0432,.0473,.0527),(-.0047,.0002,.0049,.0091))))
    for name,axis,low,high,plane in regions:
        samples=[]
        for a,b in plane:
            left=ray_axis(low,axis,a,b)
            right=ray_axis(high,axis,a,b)
            if left and right:
                samples.append({"coordinatesOnOtherAxesM":[a,b],"lowerOuterSurfaceM":left[-1],
                                "upperOuterSurfaceM":right[0],"signedClearanceM":right[0]-left[-1]})
        report[name]={"axis":axis,"samples":samples,
                      "minimumM":min((s["signedClearanceM"] for s in samples),default=None),
                      "maximumM":max((s["signedClearanceM"] for s in samples),default=None)}
    # Proximal endpoints are sampled directly on native vertices in nearby zones.
    near_clav=[v for v in points(folder/"clavicle.10d")[0] if v[0]>.011]
    near_scap=[t for t in sca if max(p[0] for p in t)>.010 and max(p[1] for p in t)>.108]
    report["acromioclavicular"]["vertexToAcromionUpperBoundM"]=min(n.point_surface_distance(p,near_scap) for p in near_clav)
    return report

def geometry_report(folder,leaf=None):
    whole=folder/"all-bones.10d" if leaf is None else leaf
    shell=n.topology_probe(whole)
    screen=crossings(whole)
    assert not screen["crossingPairs"],screen
    assert shell["triangles"]>=5500 and shell["negativeComponents"]==1 and len(shell["components"])==4,shell
    assert not shell["degenerateTriangles"] and all(not(c["openEdges"] or c["nonmanifoldEdges"] or c["windingDefects"]) for c in shell["components"])
    interface=bone_interface(folder)
    assert interface["glenohumeral"]["minimumM"] is not None and interface["glenohumeral"]["minimumM"]>0.0005,interface["glenohumeral"]
    assert interface["subacromial-superior-inferior"]["minimumM"] is not None
    assert all(r["minimumM"] is None or r["minimumM"]>0 for r in interface.values()),interface
    report={"mesh":n.pin(whole),"topology":{**shell,"pass":True},"properNonadjacentCrossings":screen,
            "skeleton":{name:{"native":n.pin(folder/(name+".10d")),
                              "boundsM":n.mesh_sections(folder/(name+".10d"))[-2:]}
                       for name in ("humerus","scapula","clavicle")},
            "articularAxisWires":interface}
    # The centre depression depth is computed at each cut on the actual native surface.
    hum=surface(folder/"humerus.10d")
    report["externalBoneLandmarks"]={
        "bicipitalAxialAnteriorSurfaceAtX_M":{str(x):ray_axis(hum,2,x,.0642)[-1] for x in (.0413,.0483,.0557)},
        "olecranonPosteriorSurfaceX40mmAtY_M":{str(y):ray_axis(hum,2,.0401,y)[0] for y in (-.1951,-.1841,-.1741)},
        "deltoidLateralSurfaceAtZ5mmForY_M":{str(y):ray_axis(hum,0,y,.0048)[-1] for y in (-.0501,-.0197,.0091)},
        "glenoidFacingNativeProfile":interface["glenohumeral"],
    }
    return {**RIGHTS,**report}

def field_values(path):
    dims,step,level,at,cell=n.decode_field(path)
    return dims,step,level,lru_cache(maxsize=None)(at),cell

def probe_field(path,seed_point,positive,negatives,expect_closed):
    dims,step,level,at,cell=field_values(path)
    seed=cell(seed_point)
    def describe(point):
        q=cell(point)
        if not all(0<=i<wide for i,wide in zip(q,dims)):
            raise ValueError((point,q,dims))
        return {"pointMm":point,"nativeNode":q,"signedDistanceMm":1000*at(q)}
    seeds=[describe(p) for p in (seed_point,*positive)]
    barriers=[describe(p) for p in negatives]
    assert all(r["signedDistanceMm"]>0 for r in seeds),seeds
    assert all(r["signedDistanceMm"]<0 for r in barriers),barriers
    parents={seed:None}
    search=deque([seed])
    end=None
    while search:
        curr=search.popleft()
        edge=any(i in (0,w-1) for i,w in zip(curr,dims))
        if edge and end is None:
            end=curr
            if not expect_closed:
                break
        for dx,dy,dz in NEIGHBORS:
            a,b,c=curr
            test=(a+dx,b+dy,c+dz)
            if test not in parents and all(0<=i<w for i,w in zip(test,dims)) and at(test)>0:
                parents[test]=curr
                search.append(test)
    assert (end is None)==expect_closed,(len(parents),end)
    if expect_closed:
        assert all(tuple(q["nativeNode"]) in parents for q in seeds)
    route=[]
    if end is not None:
        while end is not None:
            route.insert(0,end)
            end=parents[end]
    origin=unpack_from("<3f",path.read_bytes(),12)
    route_m=[{"positionM":[o+s*i for o,s,i in zip(origin,step,ix)],"signedDistanceM":at(ix)} for ix in route]
    return {"field":n.pin(path),"anchorMetres":[.001*v for v in seed_point],"nativeRouteCoordinates":route_m,"effectiveGrid":dims,"refinementLevel":level,"spacingMm":[s*1000 for s in step],
            "nativePositiveNodesAtStop":len(parents),"closed":expect_closed,"seedAndLandmarks":seeds,
            "negativeBoneWitnesses":barriers,"positiveExitInNativeNodes":route,
            "exitMinimumSignedMm":min((at(p)*1000 for p in route),default=None)}

def native_arch_axis_route(field_path,leaf):
    seed=(44,101.5,0)
    dims,step,level,at,cell=field_values(field_path)
    origin=unpack_from("<3f",field_path.read_bytes(),12)
    i,j,k=cell(seed)
    line=[]
    for x in range(i,dims[0]):
        q=(x,j,k)
        line.append({"node":q,"pointM":[a+b*c for a,b,c in zip(origin,step,q)],"signedDistanceM":at(q)})
    assert all(node["signedDistanceM"]>0 for node in line),line
    start=line[0]["pointM"]
    native_hits=ray_axis(surface(leaf),0,start[1],start[2])
    assert not any(start[0]<=v<=line[-1]["pointM"][0] for v in native_hits),native_hits
    return {"field":n.pin(field_path),"mesh":n.pin(leaf),"requestedSeedM":[v*.001 for v in seed],
            "reachedLateralFieldBoundary":True,"measuredBoneRayIntersectionsAlongRoute":0,
            "signedAdjacentAxisNodes":line,"minimumPositiveSignedDistanceM":min(q["signedDistanceM"] for q in line)}

def source_compatible(whole,local):
    full=surface(whole)
    test=surface(local)
    comparison=full[:len(test)]
    maximum=max(dist(a,b) for ta,tb in zip(comparison,test) for a,b in zip(ta,tb))
    assert maximum<.000012,(local,maximum)
    return {"whole":n.pin(whole),"local":n.pin(local),"triangles":len(test),
            "orderedMaximumVertexDistanceM":maximum,"coordinateRegistration":"Identity in right shoulder frame."}

def open_registered(full,window):
    ground=surface(full)
    chart=surface(window)
    def key(t,step):
        return tuple(tuple(round(x/step) for x in p) for p in t)
    # Quantization differs. Compare distances on a sample of indexed triangles above the crop
    # with a spatial nearest triangle lookup on an 80 micrometre quantization grid.
    from collections import defaultdict
    spatial=defaultdict(list)
    scale=.000080
    for t in ground:
        if min(p[1] for p in t)>=.0739:
            spatial[key(t,scale)[0]].append(t)
    maximum=0
    expected=0
    for triangle in chart:
        if min(p[1] for p in triangle)<.078:
            continue
        nearest=None
        first=key(triangle,scale)[0]
        for steps in product((-1,0,1),repeat=3):
            candidate=tuple(a+b for a,b in zip(first,steps))
            for found in spatial.get(candidate,()):
                error=max(dist(a,b) for a,b in zip(triangle,found))
                nearest=error if nearest is None else min(nearest,error)
        assert nearest is not None and nearest<.000012,(triangle,nearest)
        expected+=1
        maximum=max(maximum,nearest)
    return {"whole":n.pin(full),"window":n.pin(window),"registeredBoundaryTriangles":expected,
            "maximumErrorM":maximum,"originalNativeBoundaryComparisonAboveYM":.078,
            "syntheticCropBelowYM":.074,"scope":"Arch witness above the crop. The Y74 mm cortical cap stays remote from the signed arch route."}

def pick_row(path,source,plane):
    doc=json.loads(path.read_bytes())
    assert doc["source_sha256"]==n.sha(source)
    assert all(abs(a-b)<1e-8 for a,b in zip(doc["plane_abcd"],plane)),doc["plane_abcd"]
    assert doc["cut_wall_triangles"]>=200,(path,doc["cut_wall_triangles"])
    region2=[p["iri"] for p in doc["pick_groups"] if p["surface_region"]==2]
    return {"descriptor":n.pin(path),"source":n.pin(source),"planeABCDMetres":plane,
            "wallTriangles":doc["cut_wall_triangles"],"lumenTriangles":doc["lumen_triangles"],"region2":region2}

def field_report(leaf):
    m=output("medulla")

    w=output("arch-window")
    a=output("arch")
    cases=[m/"fields"/(CAVITIES[0].split("#")[-1]+".10d"),a/"fields"/(CAVITIES[1].split("#")[-1]+".10d"),
           w/"fields/open-subacromial-arch-window.10d"]
    for source in cases:
        assert n.section_bytes(source,24)==source.with_suffix(".sdfb").read_bytes()
    med,arch,window=cases
    assert n.section_bytes(leaf,1)==n.section_bytes(arch,1)
    med_report=probe_field(med.with_suffix(".sdfb"),(45,-80,1.4),
             [(42,-176,.9),(44,-121,.8),(45,-46,2.5),(47.2,-4,3.8),(48.4,44,4.3),(48.4,63,3.8)],
             [(45,-81,11.1),(55.2,-81,1.6),(41,-193,0),(48.3,72,3.8)],True)
    arch_points=[(49,101.5,1),(53,101.5,3),(57,101.5,6),(63,101.5,10)]
    arch_neg=[(42.5,111,-1),(50.5,110.1,3.6),(44,93.2,1.3),(6.2,106.3,19.7)]
    full_arch=probe_field(arch.with_suffix(".sdfb"),(44,101.5,0),arch_points,arch_neg,False)
    near_arch=probe_field(window.with_suffix(".sdfb"),(44,101.5,0),arch_points,arch_neg,False)
    native_paths=[pick_row(m/"sections"/(key+".json"),med,plane) for key,plane in MEDULLARY_SECTIONS]
    for row in native_paths:
        if row["region2"]!=[CAVITIES[0]] or row["lumenTriangles"]<350:
            raise ValueError(f"Named medullary pick did not meet the native threshold: {row}")
        contour=n.cut_contours(surface(med),row["planeABCDMetres"],True)
        assert contour["openVertices"]==0 and len(contour["cavities"])==1,contour
        row["exactMeshContour"]=contour
    open_trials=[]
    planes=(("sagittal-open-arch-x50mm",(1,0,0,-.05)),
            ("coronal-open-arch-z4p1mm",(0,0,1,-.0041)),
            ("axial-open-arch-y103mm",(0,1,0,-.103)))
    for key,plane in planes:
        row=pick_row(w/"open-arch-trials"/(key+".json"),window,plane)
        contour=n.cut_contours(surface(window),plane,True)
        assert not contour["cavities"],contour
        row["biologicalLumenTriangles"]=0
        row["exactMeshContour"]=contour
        open_trials.append(row)
    return {**RIGHTS,"pass":True,"enclosedHumeralMedullaryCanal":med_report,
            "uncroppedPrimaryField":n.pin(leaf.with_suffix(".sdfb")),"openOsseousArchFullSource":full_arch,"measuredFullLateralArchRoute":native_arch_axis_route(arch.with_suffix(".sdfb"),leaf),"openOsseousArchRegisteredWindow":near_arch,"measuredWindowLateralArchRoute":native_arch_axis_route(window.with_suffix(".sdfb"),window),
            "registeredMedullaSource":source_compatible(leaf,med),"registeredOpenArchSource":open_registered(leaf,window),
            "rosterExactTissueControls":[{"key":key,"plane":plane,"source":n.pin(output("geometry")/"controls"/(key+".10d"))} for key,plane in PLANES],
            "selectedMedullarySections":native_paths,"openArchScoringTrials":open_trials,
            "fieldPolicy":"The actual open osseous gap has separate native tissue picks and signed exterior route. Its natural sectional aperture count is zero. No bursal enclosure or capsule wall was added."}

if __name__=="__main__":
    proof=geometry_report(output("geometry"))
    n.write_json(ROOT/"native-geometry-proof.json",proof)
    print(proof["topology"]["triangles"],proof["articularAxisWires"],flush=True)
