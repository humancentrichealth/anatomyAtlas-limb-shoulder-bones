# Copyright (c) 2026 Timothy Charles Holborn
# CC BY-NC-ND 4.0 https://creativecommons.org/licenses/by-nc-nd/4.0/
"""Native shoulder package adapted via the Wave 70 author from Wave 59 golden A."""
from concurrent.futures import ThreadPoolExecutor
from sys import argv
from itertools import chain

import native_pipeline as n
from bones import humerus,scapula,clavicle

ROOT=n.HERE
JOB="LIMB-SHOULDER-BONES"
PRODUCER="w73-p5-limb-shoulder-girdle-humerus"
NS="https://schema.qualiadb.org/medical-atlas#"
ASSET="urn:qualia:anatomy:medical-atlas:limb:adult-reference:female-right-clavicle-scapula-glenoid-acromion-coracoid-and-complete-humerus-shaft-condyles-skl2:r2"
SLUG=ASSET.split(":")[-2]
CAVITIES=tuple(ASSET+"#"+s for s in ("humeral-medullary-diaphyseal-canal-lumen","supraglenoid-subacromial-osseous-arch-cavity"))
WALL=ASSET+"#proximal-limb-bone-tissue"
CORTEX=ASSET+"#humeral-cortex-and-epiphyses"
PLANES=(
 ("coronal-scapulo-humeral-girdle",(0,0,1,.0057)),
 ("sagittal-glenoid-olecranon-fossa",(1,0,0,-.0237)),
 ("axial-bicipital-intertubercular-groove",(0,1,0,-.0642)),
)
MEDULLARY_SECTIONS=(
 PLANES[0],PLANES[2],
 ("sagittal-offset-22p8mm-humeral-medullary-canal",(1,0,0,-.0465)),
)
JOINTS=(
 ("right-thorax-reference",None,.121,(0,0,0,0)),
 ("right-sternoclavicular",0,.161,(.22,.27,-.15,.22)),
 ("right-scapulothoracic",0,.164,(.31,.53,-.22,.24)),
 ("right-acromioclavicular",2,.018,(.17,.23,-.10,.15)),
 ("right-glenohumeral",2,.302,(.65,1.48,-.61,.87)),
 ("right-humeral-olecranon-fossa-datum",4,.028,(0,0,0,0)),
 ("right-bicipital-intertubercular-groove-datum",4,.041,(0,0,0,0)),
 (CAVITIES[0],4,.254,(0,0,0,0)),(CAVITIES[1],2,.051,(0,0,0,0)),
)

def vec(xs):
    return "["+",".join(n.fmt(float(x)) for x in xs)+"]"

def loft(var,rings):
    sections="["+",\n".join("["+",".join(vec(p) for p in ring)+"]" for ring in rings)+"]"
    return f'let {var}=capability.invoke("hypermedia.manifold.loft",{{sections:{sections},caps:true,interpolation:"linear",samples:1}});'

def merge(name,parts):
    items=",".join(f'{{key:"{s}",mesh:{s}}}' for s in parts)
    return [f'let {name}_parts=capability.invoke("hypermedia.manifold.sweep_assembly_profile",{{title:"{name}",parts:[{items}]}});',
            f'let {name}=capability.invoke("hypermedia.manifold.realize_instances",{{instances:{{prototype:{name}_parts.mesh,points:[[0,0,0]]}}}});']

def visual_leaf(var,mesh,role):
    return f'let {var}=capability.invoke("hypermedia.manifold.compile_10d",{{mesh:{mesh},entity_iri:"{ASSET}#{role}"}});'

def bones(only_humerus=False):
    rows=[n.HEADER.replace("# ","// "), 'requires [capability("capability.invoke")];',
          loft("humerus_outside",humerus()),loft("humerus_inside",humerus(True))]
    rows+=merge("humeral_wall",("humerus_outside","humerus_inside"))
    if not only_humerus:
        rows.extend((loft("scapular_body",scapula()),loft("clavicular_body",clavicle())))
        rows+=merge("wall_mesh",("humeral_wall","scapular_body","clavicular_body"))
    return rows

def cut(var,scope,abcd):
    return f'let {var}=capability.invoke("hypermedia.manifold.configure_interactive_cutaway",{{source:{scope}.asset,plane_abcd:{vec(abcd)}}});'

def half(var,scope,abcd):
    q,offset=abcd[:3],abcd[3]
    p=[-offset*a for a in q]
    return f'let {var}=capability.invoke("hypermedia.manifold.bisect_plane",{{mesh:{scope},plane_origin:{vec(p)},plane_normal:{vec(q)},clear_inner:false,clear_outer:true,fill_cap:false}});'

def rig():
    args=[]
    for key,parent,length,angles in JOINTS:
        iri=key if key.startswith("urn:") else ASSET+"#"+key
        p="" if parent is None else f"parent:{parent},"
        args.append(f'{{iri:"{iri}",{p}swing_twist_rad:{vec(angles)},solver_regime:0,cortical_bmd_mg_cm3:0,trabecular_bv_tv:0,bone_length_m:{length},segment_mass_kg:0,epistemic_tier:6,observation_method:0,confidence_q8:150,flags:0,provenance_assertion_idx:0}}')
    return 'let rigged=capability.invoke("hypermedia.kinetics.compile_skl2_rig",{source:sealed.asset,joints:['+",".join(args)+']});'

def seal(var,mesh,res,cavity,wall=WALL,refinement=""):
    return f'let {var}=capability.invoke("hypermedia.manifold.seal_sdf_brick_10d",{{mesh:{mesh},entity_iri:"{ASSET}",wall_iri:"{wall}",lumen_iri:"{cavity}",resolution:{res},padding:0.004,narrow_band_voxels:4.0{refinement}}});'

def source(case):
    only=case in ("medulla","medulla-quick")
    rows=bones(only)
    files={}
    if case=="geometry":
        for native,key in (("wall_mesh","all-bones"),("humeral_wall","humerus"),("scapular_body","scapula"),("clavicular_body","clavicle")):
            var=native+"_leaf"
            rows.append(visual_leaf(var,native,key))
            files[key+".10d"]=var
        for i,(key,abcd) in enumerate(PLANES):
            v=f"half_{i}"
            rows.extend((half(v,"wall_mesh",abcd),visual_leaf(v+"_leaf",v,key+"-tissue-control")))
            files[f"controls/{key}.10d"]=v+"_leaf"
    elif case=="primary":
        rows.append(seal("sealed","wall_mesh",56,CAVITIES[0]))
        rows.append(rig())
        files={f"{SLUG}.10d":"rigged.container_10d",f"{SLUG}.sdfb":"sealed.field", "whole/primary-unrigged.10d":"sealed.asset"}
        for i,(key,abcd) in enumerate(PLANES):
            var=f"reference_{i}"
            rows.append(cut(var,"sealed",abcd))
            files[f"whole/exact-references/{key}.json"]=var+".descriptor"
    elif case in ("medulla","medulla-quick"):
        region=",refinement_bounds:[[0.033,-0.185,-0.012],[0.057,0.066,0.0135]]"
        rows.append(seal("sealed","humeral_wall",48,CAVITIES[0],CORTEX,region if case=="medulla" else ""))
        stem=CAVITIES[0].split("#")[-1]
        files={f"fields/{stem}.10d":"sealed.asset",f"fields/{stem}.sdfb":"sealed.field"}
        for i,(key,abcd) in enumerate(MEDULLARY_SECTIONS):
            var=f"score_{i}"
            rows.append(cut(var,"sealed",abcd))
            files[f"sections/{key}.json"]=var+".descriptor"
    elif case=="arch-window":
        # Retain the identical proximal humeral surface from Y74 mm. The crop cap is remote from the arch interval.
        rows=[n.HEADER.replace("# ","// "), 'requires [capability("capability.invoke")];',
              loft("proximal_humeral_wall",[ring for ring in humerus() if min(p[1] for p in ring)>=.073999]),
              loft("scapular_body",scapula()),loft("clavicular_body",clavicle())]
        rows+=merge("arch_window",("proximal_humeral_wall","scapular_body","clavicular_body"))
        rows.append(seal("window","arch_window",48,CAVITIES[1],WALL,
                          ",refinement_bounds:[[0.012,0.082,-0.026],[0.063,0.121,0.036]]"))
        files={"fields/open-subacromial-arch-window.10d":"window.asset","fields/open-subacromial-arch-window.sdfb":"window.field"}
        trials=(("sagittal-open-arch-x50mm",(1,0,0,-.05)),
                ("coronal-open-arch-z4p1mm",(0,0,1,-.0041)),
                ("axial-open-arch-y103mm",(0,1,0,-.103)))
        for i,(key,abcd) in enumerate(trials):
            var=f"open_{i}"
            rows.append(cut(var,"window",abcd))
            files[f"open-arch-trials/{key}.json"]=var+".descriptor"
    elif case=="arch":
        rows.append(seal("sealed","wall_mesh",48,CAVITIES[1],WALL,
              ",refinement_bounds:[[0.001,0.072,-0.027],[0.062,0.117,0.034]]"))
        stem=CAVITIES[1].split("#")[-1]
        files={f"fields/{stem}.10d":"sealed.asset",f"fields/{stem}.sdfb":"sealed.field"}
    else:
        raise ValueError(case)
    return "\n".join(rows)+"\nlet mut asset={files:[\n"+",\n".join(f'{{key:"{key}",resource:{val}}}' for key,val in files.items())+"\n]};\n"

def produce(case):
    folder=ROOT/"native"/("primary-fixed" if case=="primary" else case)
    author=folder/"source.vibe"
    n.write_text(author,source(case))
    bundle=folder/"native.hmc"
    if not bundle.exists():
        n.native(folder,["produce","--profile","files","--quality-profile","production16","--source",author,
                         "--out",bundle,"--export-dir",folder/"export"],folder/"produce.log",timeout=3600)
    return folder/"export"

if __name__=="__main__":
    with ThreadPoolExecutor(max_workers=4) as pool:
        for done in pool.map(produce,argv[1:]):
            print(done,flush=True)
