# Copyright (c) 2026 Timothy Charles Holborn
# CC BY-NC-ND 4.0 https://creativecommons.org/licenses/by-nc-nd/4.0/
"""Make and compare small native shoulder articulation witnesses in the declared joint frames."""
from math import cos,dist,radians,sin
from pathlib import Path
import json

import native_pipeline as n
from author import JOINTS,ROOT,loft,merge,visual_leaf
from bones import scapula,clavicle,humerus
from physical import RIGHTS,output,points,crossings,bone_interface

SCAPULAR_PIVOT=(-.070,.038,-.021)
SC_PIVOT=(-.135,.126,.034)
GH_HEAD_PIVOT=(.0469,.076,.0033)
AC_SCAPULAR_WITNESS=(.0203,.1141,.0014)
AC_CLAVICULAR_WITNESS=(.0205,.1194,.0024)
HUMERAL_DISTAL=(.0401,-.194,.0053)

def rotate(point,pivot,degrees):
    x,y,z=point
    cx,cy,_=pivot
    u,v=x-cx,y-cy
    a=radians(degrees)
    return cx+u*cos(a)-v*sin(a),cy+u*sin(a)+v*cos(a),z

def state(angles,rings,part):
    scap_deg,clav_deg,hum_deg=angles
    if part=="scapula":
        return [[rotate(p,SCAPULAR_PIVOT,scap_deg) for p in ring] for ring in rings]
    if part=="clavicle":
        return [[rotate(p,SC_PIVOT,clav_deg) for p in ring] for ring in rings]
    return [[rotate(rotate(p,GH_HEAD_PIVOT,hum_deg),SCAPULAR_PIVOT,scap_deg) for p in ring] for ring in rings]

def pose_source(angles,title):
    rows=[n.HEADER.replace("# ","// "), 'requires [capability("capability.invoke")];',
          loft("humerus_outside",state(angles,humerus(),"humerus")),
          loft("humerus_inside",state(angles,humerus(True),"humerus")),
          loft("scapula",state(angles,scapula(),"scapula")),
          loft("clavicle",state(angles,clavicle(),"clavicle"))]
    rows+=merge("humerus",("humerus_outside","humerus_inside"))
    rows+=merge("all_bones",("humerus","scapula","clavicle"))
    files={}
    for structure in ("all_bones","scapula","humerus","clavicle"):
        var=structure+"_leaf"
        role=title+"-"+structure
        rows.append(visual_leaf(var,structure,role))
        files[structure.replace("_","-")+".10d"]=var
    return "\n".join(rows)+"\nlet mut asset={files:[\n"+",\n".join(f'{{key:"{key}",resource:{val}}}' for key,val in files.items())+"\n]};\n"

def author_pose(title,angles):
    target=ROOT/"native"/title
    vibe=target/"source.vibe"
    n.write_text(vibe,pose_source(angles,title))
    hmc=target/"pose.hmc"
    if not hmc.exists():
        n.native(target,["produce","--profile","files","--quality-profile","production16","--source",vibe,
                        "--out",hmc,"--export-dir",target/"export"],target/"produce.log")
    return target/"export"

def fit_state(folder,angles):
    final={}
    for name in ("clavicle","scapula","humerus"):
        rest=output("geometry")/(name+".10d")
        changed=folder/(name+".10d")
        left,old_faces=points(rest)
        right,new_faces=points(changed)
        assert old_faces==new_faces and len(left)==len(right)
        mapped=state(angles,[left],name)[0]
        residual=max(dist(a,b) for a,b in zip(mapped,right))
        assert residual<.000010,(name,residual)
        final[name]={"rest":n.pin(rest),"posed":n.pin(changed),"pointCount":len(left),"worstNativeRigidRegistrationErrorM":residual}
    screening=crossings(folder/"all-bones.10d")
    assert not screening["crossingPairs"],screening
    scap,clav,hum=angles
    transformed_head=rotate(GH_HEAD_PIVOT,SCAPULAR_PIVOT,scap)
    transformed_distal=state(angles,[[HUMERAL_DISTAL]],"humerus")[0][0]
    assert abs(dist(GH_HEAD_PIVOT,HUMERAL_DISTAL)-dist(transformed_head,transformed_distal))<1e-10
    scap_ac,clav_ac=(state(angles,[[p]],name)[0][0] for name,p in
                     (("scapula",AC_SCAPULAR_WITNESS),("clavicle",AC_CLAVICULAR_WITNESS)))
    return {"angleDegrees":{"scapulothoracic":scap,"sternoclavicular":clav,"glenohumeralRelative":hum},
            "rigidNativeReadback":final,"properIntersections":screening,
            "ACRegionalWitnessM":[scap_ac,clav_ac],"ACWitnessSeparationM":dist(scap_ac,clav_ac),
            "modelHeadCentreM":transformed_head,"humeralDistalWitnessM":transformed_distal}

if __name__=="__main__":
    witnesses={}
    for name,angles in (("pose-early-elevation",(1.1,.75,2.8)),("pose-later-elevation",(2.4,1.55,6.3))):
        assert all(radians(v)<JOINTS[i][3][1] for v,i in zip(angles,(2,1,4)))
        out=author_pose(name,angles)
        witnesses[name]=fit_state(out,angles)
    assert witnesses["pose-later-elevation"]["humeralDistalWitnessM"][0]>witnesses["pose-early-elevation"]["humeralDistalWitnessM"][0]
    n.write_json(ROOT/"native-motion-proof.json",{**RIGHTS,"pass":True,"motionPlane":"Model AP axis +Z in the neutral anthropometric frame",
                "scapulothoracicPivotM":SCAPULAR_PIVOT,"sternoclavicularPivotM":SC_PIVOT,"glenohumeralPivotM":GH_HEAD_PIVOT,
                "twoNativeDynamicWitnessStates":witnesses,
                "engineeringScope":"Small prescribed rigid elevations and parent-child registration. The synthetic numerical angles and contact witness locations do not specify empirical individual ranges or living arthrokinetics."})
    print("native elevation witnesses verified",flush=True)
