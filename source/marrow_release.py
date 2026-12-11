# Copyright (c) 2026 Timothy Charles Holborn
# CC BY-NC-ND 4.0 https://creativecommons.org/licenses/by-nc-nd/4.0/
"""Reissue the unchanged shoulder anatomy with marrow semantics and direct primary picks."""
from concurrent.futures import ThreadPoolExecutor
from math import isclose
from shutil import copyfile
from struct import unpack_from
from pathlib import Path
import json

import native_pipeline as n
import release as prior
from author import ASSET,CAVITIES,PRODUCER,JOB,ROOT,SLUG
from marrow import OLD,CANON,BONE_VALUES,OCCUPANCY,STRATA,QUAL,cut_trials,reissue_primary
from marrow_semantics import prepare
from direct_pick import raster
from physical import field_report,RIGHTS

SCRIPTS=("marrow.py","marrow_semantics.py","direct_pick.py","marrow_release.py")
SOURCE_KEYS=("element.n3","element.shacl.ttl","element.shex","element.q42",SLUG+".q42","manifest.q42.yaml","species.md",
             "source-register.json","native-vault-readback.json","field-signed-proof.json")

def amended_inventory(new_leaf,desc):
    table=json.loads((OLD/"strict-members.json").read_bytes())["members"]
    pairs={r["memberKey"].removeprefix("outputs/"):OLD/"export"/r["memberKey"].removeprefix("outputs/") for r in table}
    paths={**pairs,**{key:CANON/key for key in SOURCE_KEYS},SLUG+".10d":new_leaf,SLUG+".sdfb":new_leaf.with_suffix(".sdfb")}
    paths["sections/"+desc.name]=desc
    paths["evidence/direct-primary-cut-replay.json"]=CANON/"direct-primary-cut-replay.json"
    paths["evidence/primary-rig-bone-metadata.json"]=CANON/"primary-rig-bone-metadata.json"
    paths["history/prior-rigged-primary.10d"]=OLD/"export"/(SLUG+".10d")
    trial=ROOT/"native/primary-marrow-trials/export/direct-primary"
    paths.update({"history/original-direct-primary-probes/"+p.name:p for p in sorted(trial.glob("*.json"))})
    paths["authoring/native-marrow-primary-regenerated.vibe"]=new_leaf.parents[1]/"source.vibe"
    paths["authoring/native-direct-primary-amended.vibe"]=desc.parents[2]/"source.vibe"
    paths.update({"authoring/"+name:ROOT/name for name in SCRIPTS})
    return paths

def compare_rig(leaf):
    meta=prior.rig_readback(leaf)
    section=n.section_bytes(leaf,16)
    shown=[]
    for i,row in enumerate(meta):
        short=row["iri"].split("#")[-1]
        if short not in BONE_VALUES:
            continue
        cortical,bvtv=unpack_from("<2f",section,32+64*i+32)
        expected_cortical,expected_bvtv,bone=BONE_VALUES[short]
        assert cortical==expected_cortical and isclose(bvtv,expected_bvtv,abs_tol=1e-7),(short,cortical,bvtv)
        shown.append({**row,"parameterEvidenceStatus":"fictional-teaching-values-no-patient-inference","bone":bone,
                      "cortical_bmd_mg_cm3":cortical,"trabecular_bv_tv":bvtv,"nativeByteOffset":32+64*i+32})
    assert len(shown)==3
    return {**RIGHTS,"pass":True,"leaf":n.pin(leaf),"replacedNativeLeaf":n.pin(OLD/"export"/(SLUG+".10d")),
            "inlineMeshSectionIdentical":True,"SDFBSectionIdentical":True,"wholeNominalResolution":56,
            "humeralCompartmentOccupancy":OCCUPANCY,"humeralStrata":STRATA,"updatedNativeJointValues":shown}

def preserve_and_replace(path,body):
    archive=ROOT/"prior-to-osteological-amendment"/path.name
    archive.parent.mkdir(exist_ok=True)
    if not archive.exists():
        copyfile(path,archive)
    n.write_json(path,body,overwrite=True)

def execute():
    prepare()
    updated=reissue_primary()
    assert n.section_bytes(updated,1)==n.section_bytes(OLD/"export"/(SLUG+".10d"),1)
    assert n.section_bytes(updated,24)==n.section_bytes(OLD/"export"/(SLUG+".10d"),24)
    field=updated.with_suffix(".sdfb")
    assert field.read_bytes()==n.section_bytes(updated,24)
    cut_root=cut_trials(ROOT/"native/direct-primary-marrow-final",updated,(QUAL,))
    desc=cut_root/"direct-primary"/(QUAL[0]+".json")
    direct=raster(updated,field,desc)
    directed=n.write_json(CANON/"direct-primary-cut-replay.json",direct)
    body=compare_rig(updated)
    rig_proof=n.write_json(CANON/"primary-rig-bone-metadata.json",body)
    signed=field_report(updated)
    signed["compartmentOccupancy"]=OCCUPANCY
    signed["humeralStrata"]=STRATA
    signed["eligibleCutDirectlyOnCanonicalPrimary"]=direct
    field_receipt=n.write_json(CANON/"field-signed-proof.json",signed)
    prior.CANON=CANON
    prior.inventory=lambda:amended_inventory(updated,desc)
    bundle=prior.seal_bundle()
    leaf=CANON/"export"/(SLUG+".10d")
    assert n.sha(leaf)==direct["registeredSource"]["sha256"]
    rig=prior.rig_readback(leaf)
    with ThreadPoolExecutor(max_workers=4) as pool:
        operations=[pool.submit(call) for call in (lambda:prior.native_strict(bundle),lambda:prior.native_previews(leaf,bundle),
                     prior.native_verify,lambda:prior.validate(CANON,leaf,rig))]
        (strict,members),views,verify,validation=[op.result() for op in operations]
    old=json.loads((OLD/"target-review-inputs.json").read_bytes())
    targets=old["targetReviews"]
    archive_members="outputs/sections/"+desc.name
    targets[CAVITIES[0]]={"mode":"enclosed","member":archive_members,
        "sourceSha256":n.sha(leaf),"genuineLumenTriangles":direct["nativeFullPrimaryRegion2Triangles"],
        "nativeConservativeStrictlyInsideTriangles":direct["trianglesWithAllVerticesStrictlyInsideNativeAnatomicalContour"],
        "artifacts":[directed,field_receipt,members],"compartmentOccupancy":OCCUPANCY,
        "directlyOnCanonicalPrimary":True}
    targets[CAVITIES[1]]["artifacts"]=[field_receipt,n.pin(ROOT/"native-geometry-proof.json"),members]
    target=n.write_json(CANON/"target-review-inputs.json",{**RIGHTS,"pass":True,"bundle":n.pin(bundle),"primary":n.pin(leaf),"targetReviews":targets})
    extensions=[field_receipt,directed,rig_proof,target,validation,verify,members,
                n.pin(CANON/"native-vault-readback.json"),n.pin(ROOT/"native-motion-proof.json"),
                n.pin(ROOT/"native-geometry-proof.json"),n.pin(CANON/"source-register.json")]
    scope=prior.SCOPE+" The primary sagittal medullary cut is verified directly on the canonical 56-brick leaf."
    open_scope=prior.OPEN+" Marrow normally occupies the osteological canal. The added SKL2 densities are fictional teaching values with no patient inference."
    root_selection=ROOT/"selection.json"
    old_handoff=ROOT/"producer-handoff.json"
    files={"leaf":n.pin(leaf),"field":n.pin(leaf.with_suffix(".sdfb")),"bundle":n.pin(bundle),
           "elementVault":n.pin(CANON/"element.q42"),"structureVault":n.pin(CANON/(SLUG+".q42"))}
    selection={**RIGHTS,"job":JOB,"assetId":ASSET,"producer":PRODUCER,"scope":scope,"openScope":open_scope,
        "mode":"repaired","packageRoot":ROOT.as_posix(),"files":files,"threeViews":views,"strictHmc":n.pin(strict),"reviewEvidence":extensions}
    preserve_and_replace(root_selection,selection)
    artifacts=[ROOT/name for name in (*SCRIPTS,*prior.SCRIPTS)]
    artifacts+=list(path for path in CANON.rglob("*") if path.is_file() and path.suffix!=".lock" and "/strict/export/" not in path.as_posix())
    artifacts.extend((root_selection,ROOT/"native-motion-proof.json",ROOT/"native-geometry-proof.json",
                      ROOT/"prior-to-osteological-amendment/selection.json",OLD/"strict-members.json"))
    artifacts.extend(n.pin(x)["path"] for x in (updated,field,desc))
    handoff={**RIGHTS,"schema":"qualia.anatomy.producer-handoff/v1","assetId":ASSET,"job":JOB,"producer":PRODUCER,
        "memberKey":"outputs/"+SLUG+".10d","scope":scope,"openScope":open_scope,"reopenMatch":True,"threeViews":views,
        "strictHmc":n.pin(strict),"targetReviews":targets,"compartmentOccupancy":OCCUPANCY,"humeralStrata":STRATA,
        "marrowAwareNativeRig":rig_proof,"artifacts":[n.pin(path) for path in dict.fromkeys(Path(p) for p in artifacts)]}
    preserve_and_replace(old_handoff,handoff)
    print("AMENDED",n.sha(bundle),n.sha(root_selection),n.sha(old_handoff),flush=True)

if __name__=="__main__":
    execute()
