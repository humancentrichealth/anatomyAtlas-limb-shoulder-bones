# Copyright (c) 2026 Timothy Charles Holborn
# CC BY-NC-ND 4.0 https://creativecommons.org/licenses/by-nc-nd/4.0/
"""Direct full-primary medullary cut tests and a marrow-aware SKL2 reissue."""
from pathlib import Path
from math import radians,sin,cos
import json
import native_pipeline as n
from author import ASSET
from author import JOINTS,SLUG,ROOT,vec,bones,seal,CAVITIES
from physical import RIGHTS,output,field_values,source_compatible

OLD=ROOT/"canonical-final"
SOURCE=OLD/"export"/(SLUG+".10d")
STAGING=ROOT/"native"/"marrow-primary-v2"
CANON=ROOT/"canonical-marrow-v2"
OCCUPANCY="osteological-medullary-canal-in-vivo-marrow-occupied"
STRATA=("periosteum","cortical_diaphysis","trabecular_metaphysis","endosteal_medullary_cavity")
QUAL=("sagittal-offset-22p8mm-primary-medullary-canal",(1,0,0,-.0465))
PLANES=(QUAL,
 ("axial-midshaft-y-minus-90mm-primary-medullary-canal",(0,1,0,.0901)),
 ("coronal-offset-z2mm-primary-medullary-canal",(0,0,1,-.0021)),
 ("sagittal-oblique-3deg-primary-medullary-canal",(cos(radians(3)),sin(radians(3)),0,-.0419)),
)
BONE_VALUES={
 "right-sternoclavicular":(1075,.15,"clavicle"),
 "right-scapulothoracic":(1025,.19,"scapula"),
 "right-glenohumeral":(1120,.21,"humerus"),
}

def run_vibe(folder,lines,outputs,source):
    author=folder/"source.vibe"
    blob=n.HEADER.replace("# ","// ")+'requires [capability("capability.invoke")];\n'
    items=",\n".join(f'{{key:"{key}",resource:{res}}}' for key,res in outputs.items())
    blob+="\n".join(lines)+"\nlet mut asset={files:[\n"+items+"\n]};\n"
    n.write_text(author,blob)
    bundle=folder/"native.hmc"
    if not bundle.exists():
        n.native(folder,["produce","--profile","files","--quality-profile","production16","--source",author,
                         "--out",bundle,"--export-dir",folder/"export","--input","primary.10d","10d",source],folder/"produce.log")
    return folder/"export"

def cut_trials(folder,source,planes):
    lines=[]; outputs={}
    for i,(name,plane) in enumerate(planes):
        var=f"section_{i}"
        lines.append(f'let {var}=capability.invoke("hypermedia.manifold.configure_interactive_cutaway",{{source:"primary.10d",plane_abcd:{vec(plane)}}});')
        outputs[f"direct-primary/{name}.json"]=var+".descriptor"
    out=run_vibe(folder,lines,outputs,source)
    for name,_ in planes:
        doc=json.loads((out/"direct-primary"/(name+".json")).read_bytes())
        assert doc["source_sha256"]==n.sha(source),(name,doc["source_sha256"],n.sha(source))
        print(name,doc["cut_wall_triangles"],doc["lumen_triangles"],flush=True)
    return out

def rig_args():
    args=[]
    for name,parent,length,angles in JOINTS:
        iri=name if name.startswith("urn:") else ASSET+"#"+name
        p="" if parent is None else f"parent:{parent},"
        cortical,bvtv,_=BONE_VALUES.get(name,(0,0,""))
        args.append(f'{{iri:"{iri}",{p}swing_twist_rad:{vec(angles)},solver_regime:0,cortical_bmd_mg_cm3:{cortical},trabecular_bv_tv:{bvtv},bone_length_m:{length},segment_mass_kg:0,epistemic_tier:6,observation_method:0,confidence_q8:150,flags:0,provenance_assertion_idx:0}}')
    return ",".join(args)

def reissue_primary():
    folder=ROOT/"native/marrow-primary-regenerated"
    rows=bones()
    rows.append(seal("sealed","wall_mesh",56,CAVITIES[0]))
    rows.append('let rigged=capability.invoke("hypermedia.kinetics.compile_skl2_rig",{source:sealed.asset,joints:['+rig_args()+']});')
    keys={SLUG+".10d":"rigged.container_10d",SLUG+".sdfb":"sealed.field","whole/primary-unrigged.10d":"sealed.asset"}
    lines=",\n".join(f'{{key:"{key}",resource:{res}}}' for key,res in keys.items())
    author=folder/"source.vibe"
    n.write_text(author,"\n".join(rows)+"\nlet mut asset={files:[\n"+lines+"\n]};\n")
    native=folder/"native.hmc"
    if not native.exists():
        n.native(folder,["produce","--profile","files","--quality-profile","production16","--source",author,
                        "--out",native,"--export-dir",folder/"export"],folder/"produce.log")
    active=folder/"export"/(SLUG+".10d")
    assert n.section_bytes(active,1)==n.section_bytes(SOURCE,1)
    assert n.section_bytes(active,24)==n.section_bytes(SOURCE,24)
    return active


if __name__=="__main__":
    from sys import argv
    if argv[-1]=="trials":
        cut_trials(ROOT/"native/primary-marrow-trials",SOURCE,PLANES)
    else:
        print(reissue_primary(),flush=True)
