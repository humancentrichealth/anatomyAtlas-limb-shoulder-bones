# Copyright (c) 2026 Timothy Charles Holborn
# CC BY-NC-ND 4.0 https://creativecommons.org/licenses/by-nc-nd/4.0/
"""Canonical native release with verified open/closed target dispositions."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from struct import unpack_from
import json

import native_pipeline as n
from author import ASSET,CAVITIES,JOINTS,JOB,PRODUCER,ROOT,SLUG,WALL
from physical import RIGHTS,output,field_report
from semantics import SCOPE,OPEN,prepare,validate

CANON=ROOT/"canonical-final"
SCRIPTS=("author.py","bones.py","crossings.py","motion.py","native_pipeline.py","physical.py","semantics.py","release.py")
NATIVE_CASES=("primary","geometry","medulla","arch","arch-window","pose-early-elevation","pose-later-elevation")

def rig_readback(leaf):
    raw=n.section_bytes(leaf,16)
    cbld=n.section_bytes(leaf,8)
    version,_,count=unpack_from("<HHH",raw,4)
    assert raw[:4]==b"SKL2" and (version,count)==(2,len(JOINTS))
    rows=[]
    for i,(name,parent,length,angles) in enumerate(JOINTS):
        iri=name if name.startswith("urn:") else ASSET+"#"+name
        at=32+64*i
        ident,actual_parent=unpack_from("<QH",raw,at)
        bounds=unpack_from("<4f",raw,at+16)
        assert ident==n.q_hash(iri) and actual_parent==(65535 if parent is None else parent)
        assert all(abs(a-b)<1e-6 for a,b in zip(bounds,angles)),(name,bounds)
        if iri in CAVITIES:
            assert iri.encode("utf-8") in cbld
        rows.append({"iri":iri,"parentIndex":actual_parent,"boundAngles":bounds,"boneLengthModelM":length,
                     "swingLimitEncoding":"swingY, swingZ, twistMinimum, twistMaximum"})
    return rows

def inventory():
    paths={}
    for case in NATIVE_CASES:
        source=output(case)
        assert source.is_dir(),source
        paths[f"authoring/native-{case}.vibe"]=source.parent/"source.vibe"
        for path in sorted(source.rglob("*")):
            if path.is_file():
                key=path.relative_to(source).as_posix()
                if case.startswith("pose-"):
                    key=f"motion/{case}/{key}"
                elif case=="geometry" and key.endswith(".10d") and not key.startswith("controls/"):
                    key=f"anatomy/{key}"
                if key in paths:
                    raise ValueError(f"Duplicate native key {key}")
                paths[key]=path
    for key in ("element.n3","element.q42",SLUG+".q42","element.shacl.ttl","element.shex","rights/authorship.n3",
                "spatial-rules.n3","manifest.q42.yaml","species.md","source-register.json","native-vault-readback.json","field-signed-proof.json"):
        paths[key]=CANON/key
    for key in ("native-geometry-proof.json","native-motion-proof.json"):
        paths["evidence/"+key]=ROOT/key
    paths.update({"authoring/"+key:ROOT/key for key in SCRIPTS})
    return paths

def seal_bundle():
    bundle=CANON/(SLUG+".hmc")
    if bundle.exists():
        return bundle
    source=CANON/"canonical-pack.vibe"
    keys=[]; args=[]
    for i,(key,path) in enumerate(inventory().items()):
        kind={".sdfb":"binary",".py":"text"}.get(path.suffix,path.suffix[1:])
        handle=f"resource-{i:03d}"
        keys.append(f'{{key:"{key}",kind:"{kind}",input:"{handle}"}}')
        args.extend(("--input",handle,kind,path))
    n.write_text(source,n.HEADER.replace("# ","// ")+"let mut asset={files:[\n"+",\n".join(keys)+"\n]};\n")
    n.native(CANON,["produce","--profile","files","--quality-profile","production16","--source",source,
                 "--out",bundle,"--export-dir",CANON/"export","--present",CANON/(SLUG+".html"),*args],CANON/"pack.log")
    return bundle

def native_strict(bundle):
    strict=CANON/"strict"/bundle.name
    strict.parent.mkdir(exist_ok=True)
    if not strict.exists():
        n.native(CANON,["produce","--reopen",bundle,"--out",strict,"--export-dir",strict.parent/"export"],CANON/"strict.log")
    assert n.sha(bundle)==n.sha(strict)
    records=[]
    for key,original in inventory().items():
        selected=CANON/"export"/key
        restored=strict.parent/"export"/key
        digest=n.sha(original)
        assert n.sha(selected)==n.sha(restored)==digest,key
        records.append({"memberKey":"outputs/"+key,"sha256":digest})
    receipt=n.write_json(CANON/"strict-members.json",{**RIGHTS,"pass":True,"bundle":n.pin(bundle),
               "strict":n.pin(strict),"memberCount":len(records),"members":records})
    return strict,receipt

def native_previews(leaf,bundle):
    out=CANON/"preview"
    if not out.exists():
        n.native(CANON,["preview","--asset",leaf,"--out",out,"--hmc",bundle,"--asset-key",f"outputs/{SLUG}.10d"],CANON/"preview.log",gpu=True)
    return {k:n.pin(out/f"{name}-view-assumed.png") for k,name in (("front","front"),("side","side"),("threeQuarter","three-quarter"))}

def native_verify():
    result=json.loads(n.native(CANON,["verify-outputs",CANON/"export"],timeout=400).stdout)
    assert result["overall_technical_status"]=="pass",result
    return n.write_json(CANON/"native-verify.json",{**RIGHTS,**result})

def target_packet(field,geometry,leaf,bundle):
    signed_path=CANON/"field-signed-proof.json"
    med=max(field["selectedMedullarySections"],key=lambda row:row["lumenTriangles"])
    open_=[q for q in field["openArchScoringTrials"] if q["lumenTriangles"]==0]
    if not open_:
        open_=field["openArchScoringTrials"]
    selected=next((q for q in open_ if Path(q["descriptor"]["path"]).stem=="sagittal-open-arch-x50mm"),max(open_,key=lambda q:q["wallTriangles"]))
    evidence=[n.pin(signed_path),n.pin(ROOT/"native-geometry-proof.json"),n.pin(CANON/"strict-members.json")]
    med_ref="outputs/sections/"+Path(med["descriptor"]["path"]).name
    open_ref="outputs/open-arch-trials/"+Path(selected["descriptor"]["path"]).name
    gate={
        CAVITIES[0]:{"mode":"enclosed","member":med_ref,"genuineLumenTriangles":med["lumenTriangles"],
                     "sourceSha256":med["source"]["sha256"],"wallIri":ASSET+"#humeral-cortex-and-epiphyses",
                     "artifacts":evidence},
        CAVITIES[1]:{"mode":"naturally-open","member":open_ref,"genuineLumenTriangles":0,
                     "sourceSha256":selected["source"]["sha256"],"tissueIri":WALL,
                     "adjudication":"wave73-user-open-anatomy","artifacts":evidence,
                     "landmarkMeasurement":geometry["articularAxisWires"]["subacromial-superior-inferior"],
                     "signedRoute":field["measuredWindowLateralArchRoute"],
                     "failedLumenResult":[{"nativeMember":"outputs/open-arch-trials/"+Path(row["descriptor"]["path"]).name,
                          "sourceSha256":row["source"]["sha256"],"descriptorSha256":row["descriptor"]["sha256"],
                          "allRendererLumenTriangles":row["lumenTriangles"],"trueLumenTriangles":row["biologicalLumenTriangles"],
                          "wallTriangles":row["wallTriangles"]} for row in field["openArchScoringTrials"]]},
    }
    record=n.write_json(CANON/"target-review-inputs.json",{**RIGHTS,"pass":True,"primary":n.pin(leaf),
                         "bundle":n.pin(bundle),"targetReviews":gate})
    return gate,record

def run():
    prepare(CANON)
    field=field_report(output("primary")/(SLUG+".10d"))
    signed=n.write_json(CANON/"field-signed-proof.json",field)
    geometry=json.loads((ROOT/"native-geometry-proof.json").read_bytes())
    bundle=seal_bundle()
    leaf=CANON/"export"/(SLUG+".10d")
    brick=CANON/"export"/(SLUG+".sdfb")
    assert n.section_bytes(leaf,24)==brick.read_bytes()
    assert n.section_bytes(leaf,1)==n.section_bytes(output("geometry")/"all-bones.10d",1)
    meta=n.identity_from_10d(leaf)
    assert all(meta[k] for k in ("has_holo","has_cbld","has_sdfb","has_skl2","inline_mesh")) and not meta["has_aref"]
    assert meta["mesh_triangle_count"]>=5500
    rig=rig_readback(leaf)
    with ThreadPoolExecutor(max_workers=4) as pool:
        futures=[pool.submit(fn) for fn in (lambda:native_strict(bundle),lambda:native_previews(leaf,bundle),
                   native_verify,lambda:validate(CANON,leaf,rig))]
        (strict,member_receipt),views,verify,validation=[x.result() for x in futures]
    anatomy=n.write_json(CANON/"native-rig-identity.json",{**RIGHTS,"pass":True,"leaf":n.pin(leaf),
             "field":n.pin(brick),"primaryNominalResolution":56,"secondaryNominalResolution":48,
             "paddingM":.004,"bandVoxels":4,"native":meta,"namedRig":rig})
    targets,target_receipt=target_packet(field,geometry,leaf,bundle)
    evidence=[signed,member_receipt,verify,validation,anatomy,target_receipt]
    evidence.extend(n.pin(path) for path in (CANON/"native-vault-readback.json",CANON/"source-register.json",
                        ROOT/"native-motion-proof.json",ROOT/"native-geometry-proof.json"))
    files={"leaf":n.pin(leaf),"field":n.pin(brick),"bundle":n.pin(bundle),"elementVault":n.pin(CANON/"element.q42"),
           "structureVault":n.pin(CANON/(SLUG+".q42"))}
    row={"job":JOB,"assetId":ASSET,"producer":PRODUCER,"scope":SCOPE,"openScope":OPEN,"mode":"repaired",
         "packageRoot":ROOT.as_posix(),"files":files,"threeViews":views,"strictHmc":n.pin(strict),"reviewEvidence":evidence}
    selection=n.write_json(ROOT/"selection.json",{**RIGHTS,**row})
    artifacts=[ROOT/name for name in SCRIPTS]+[ROOT/"native-motion-proof.json",ROOT/"native-geometry-proof.json",ROOT/"selection.json"]
    artifacts.extend(path for path in CANON.rglob("*") if path.is_file() and path.suffix!=".lock" and "/strict/export/" not in path.as_posix())
    artifacts.extend(path for path in (ROOT/"native/primary/produce.log",ROOT/"native/primary/source.vibe") if path.exists())
    handoff={**RIGHTS,"schema":"qualia.anatomy.producer-handoff/v1","assetId":ASSET,"job":JOB,"producer":PRODUCER,
             "memberKey":f"outputs/{SLUG}.10d","scope":SCOPE,"openScope":OPEN,"nativeGeometry":meta,
             "reopenMatch":True,"selection":selection,"strictHmc":n.pin(strict),"threeViews":views,
             "targetReviews":targets,"artifacts":[n.pin(path.resolve()) for path in dict.fromkeys(artifacts)]}
    saved=n.write_json(ROOT/"producer-handoff.json",handoff)
    print(JOB,[n.sha(bundle),selection["sha256"],saved["sha256"]],flush=True)

if __name__=="__main__":
    run()
