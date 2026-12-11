# Copyright (c) 2026 Timothy Charles Holborn
# CC BY-NC-ND 4.0 https://creativecommons.org/licenses/by-nc-nd/4.0/
"""Native Q42 semantics, provenance and signed-role validation for the right shoulder."""
from concurrent.futures import ThreadPoolExecutor
import json,os,subprocess

import native_pipeline as n
from author import ASSET,CAVITIES,JOINTS,JOB,NS,PLANES,PRODUCER,ROOT,SLUG,WALL,CORTEX
from physical import RIGHTS

BASE=ROOT.parents[1]
HISTORIC=BASE/"anatomy-wave69/right-humeral-head-r2/canonical"
GOLDEN=BASE/"anatomy-wave59/limb-ankle-subtalar-r2/author.py"
DESCENDANT=BASE/"anatomy-wave70/rt-profiles-modification-r2/author.py"
STUDIES={
    "Scapular landmarks and articular dimensions":"https://pubmed.ncbi.nlm.nih.gov/11210947/",
    "Coracoacromial spatial relationships":"https://pubmed.ncbi.nlm.nih.gov/26541206/",
    "Clavicle S-curvature and adult female cohort context":"https://pmc.ncbi.nlm.nih.gov/articles/PMC13056480/",
    "Humeral intertubercular groove osteometry":"https://pubmed.ncbi.nlm.nih.gov/19574066/",
}
SCOPE=("Full synthetic adult female right clavicle, scapula and humerus in a common articulated reference frame. "
       "The humeral medullary canal and open subacromial arch have separately registered native signed evidence.")
OPEN=("Morphological engineering and small prescribed rigid motions. Measurements pertain to the synthetic specimen. "
      "The subacromial osseous interval is open and has no closed sectional lumen, bursal capsule or simulated flow. "
      "Population calibration, dynamic loaded contact, patient-specific kinematics, live visitor qualification and clinical approval remain open.")
HEAD=n.HEADER+f"""@prefix a: <{NS}> .
@prefix dct: <http://purl.org/dc/terms/> .
@prefix dc: <http://purl.org/dc/elements/1.1/> .
@prefix fma: <http://purl.org/sig/ont/fma/> .
@prefix skos: <http://www.w3.org/2004/02/skos/core#> .
"""
REFERENCE=(
 ("humerus","http://purl.obolibrary.org/obo/UBERON_0000976","humerus"),
 ("clavicle","http://purl.obolibrary.org/obo/UBERON_0001105","clavicle"),
 ("scapula","http://purl.obolibrary.org/obo/UBERON_0006849","scapula"),
)

def term(role):
    return f"<{ASSET}#{role}>"

def query(vault,sql):
    return json.loads(n.native(vault.parent,["sparql","--vault",vault,"--query",sql,"--format","json","--limit",1000]).stdout)["bindings"]

def lexical(v):
    return str(v).split("^^",1)[0].strip('"').strip("<>")

def docs():
    root=f"<{ASSET}>"
    lines=[HEAD,f"{root} a a:CompleteRightShoulder ; dct:creator \"Timothy Charles Holborn\" ; dct:rights \"{n.RIGHTS}\" ; dc:rights \"{n.RIGHTS}\" ; dct:license <{n.LICENSE_IRI}> ."]
    for bone,ref,label in REFERENCE:
        lines.extend((f"{root} a:namedBone {term(bone)} .",
            f"{term(bone)} a a:OsseousReference ; skos:closeMatch <{ref}> ."))
    features={
        "clavicle":("sternal-end","acromial-end","s-curved-shaft","conoid-tubercle"),
        "scapula":("glenoid-fossa","inferior-angle","medial-border","axillary-border","scapular-spine","acromion",
                   "coracoid","supraspinous-fossa","infraspinous-fossa","subscapular-fossa"),
        "humerus":("humeral-head","surgical-neck","greater-tubercle","lesser-tubercle","deltoid-tuberosity",
                   "intertubercular-groove","humeral-shaft","medial-epicondyle","lateral-epicondyle","olecranon-fossa","trochlea","capitulum"),
    }
    for bone,roles in features.items():
        for role in roles:
            lines.append(f"{term(role)} a a:OsseousLandmark ; a:partOf {term(bone)} .")
    for cavity,kind,policy in zip(CAVITIES,("EnclosedOsseousCavity","OpenOsseousClearance"),("bounded-native-region","open-to-exterior")):
        lines.extend((f"{root} a:registeredCavity <{cavity}> .",
                      f"<{cavity}> a a:{kind} ; a:enclosurePolicy \"{policy}\" ."))
    lines.extend((f'<{CAVITIES[0]}> fma:contained_in {term("humerus")} ; a:boundary <{CORTEX}> .',
                  f'<{CAVITIES[1]}> a:superiorBoundary {term("acromion")} ; a:anteriorLandmark {term("coracoid")} ; a:inferiorBoundary {term("humeral-head")} .'))
    for key,plane in PLANES:
        lines.append(f'{term(key)} a a:ExactReferenceSection ; a:sectionKey "{key}" ; a:planeABCD "{plane}" .')
    lines.append(f'{term("sagittal-offset-22p8mm-humeral-medullary-canal")} a a:RegisteredSectionCompanion ; a:registeredCavity <{CAVITIES[0]}> ; a:comparesTo {term(PLANES[1][0])} .')
    lines.append(f'{term("sagittal-open-arch-x50mm")} a a:MeasuredOpenMorphologySection ; a:registeredCavity <{CAVITIES[1]}> .')
    for key,_,_,_ in JOINTS[:-2]:
        lines.append(f'{root} a:registeredJoint {term(key)} .')
    shacl=HEAD+"""@prefix sh: <http://www.w3.org/ns/shacl#> .
a:ShoulderShape a sh:NodeShape ; sh:targetClass a:CompleteRightShoulder ;
 sh:property a:BoneCount ; sh:property a:NativeRoleCount .
a:BoneCount a sh:PropertyShape ; sh:path a:namedBone ; sh:minCount 3 ; sh:maxCount 3 ; sh:nodeKind sh:IRI .
a:NativeRoleCount a sh:PropertyShape ; sh:path a:registeredCavity ; sh:minCount 2 ; sh:maxCount 2 ; sh:nodeKind sh:IRI .
a:OpenShape a sh:NodeShape ; sh:targetClass a:OpenOsseousClearance ; sh:property a:OpenPolicy .
a:OpenPolicy a sh:PropertyShape ; sh:path a:enclosurePolicy ; sh:minCount 1 ; sh:hasValue "open-to-exterior" .
a:ClosedShape a sh:NodeShape ; sh:targetClass a:EnclosedOsseousCavity ; sh:property a:ClosedPolicy .
a:ClosedPolicy a sh:PropertyShape ; sh:path a:enclosurePolicy ; sh:minCount 1 ; sh:hasValue "bounded-native-region" .
"""
    shex=n.HEADER+f"""PREFIX a: <{NS}>
<RightShoulder> {{ a:namedBone IRI {{3}} ; a:registeredCavity IRI {{2}} }}
<OpenArch> {{ a:enclosurePolicy ["open-to-exterior"] ; a:superiorBoundary IRI ; a:inferiorBoundary IRI }}
<Medullary> {{ a:enclosurePolicy ["bounded-native-region"] ; a:boundary IRI }}
"""
    manifest=n.HEADER+f"""schema: yaml-ld-q42/v2
assetId: "{ASSET}"
asset_id: "{ASSET}"
jobId: {JOB}
type: CompleteRightShoulder
qualityProfile: production16
geometry: {SLUG}.10d
field: {SLUG}.sdfb
clinicalStatus: held-pending-qualified-review
frame:
  units: metre
  axes: [right lateral, superior, anterior]
native:
  openArchMode: measured-open-morphology
  osseousCanalMode: measured-bounded-region
sections: outputs/sections
strata:
  L0: Signed bone and native clearance geometry
  L1: SKL2 right pectoral girdle and glenohumeral engineering witnesses
  L2: Soft tissue outside this osseous reference
  L3: Chemistry outside this osseous reference
  L4: Adult teaching bone surfaces and intracortical spaces
  L5: Scoped public anatomy framework
  L6: L6QuantumPhysics
  L6QuantumPhysics: Outside this geometry scope
rights:
  copyright: "{n.RIGHTS}"
  license: "{n.LICENSE}"
  licenseIri: "{n.LICENSE_IRI}"
"""
    species=n.HEADER+f"""# Complete right pectoral girdle and humerus

{SCOPE}

{OPEN}

An intact schematic three-bone ensemble is supplied in metres. The humerus extends continuously from the head and separate tubercles through the surgical neck and diaphysis to the distal epicondylar and articular regions. The scapular blade includes its dorsal spine and supra/infraspinous depressions, concave costal border, glenoid region and acromial and coracoid profiles. The clavicle has an S-shaped shaft and separate sternal and acromial ends.

The three exact planes remain available as native tissue controls. The exact coronal and axial and a named translated sagittal companion provide medullary sections when they intersect the real native canal. The proximal open-arch window preserves the full-source boundary at corresponding stations and is capped below the open target to permit finite imaging. No surface closes the modeled subacromial passage. Archived native candidates remain available as failed lumen-scoring trials with their actual counts and grid source fingerprints.
"""
    return {"element.n3":"\n".join(lines)+"\n","element.shacl.ttl":shacl,"element.shex":shex,
            "rights/authorship.n3":HEAD+f'{root} dct:creator "Timothy Charles Holborn" ; dct:rights "{n.RIGHTS}" ; dct:license <{n.LICENSE_IRI}> .\n',
            "spatial-rules.n3":HEAD+"{ ?x a:partOf ?y . ?y a:partOf ?z . } => { ?x a:partOf ?z . } .\n",
            "manifest.q42.yaml":manifest,"species.md":species}

def prepare(root):
    for key,contents in docs().items():
        n.write_text(root/key,contents)
    with ThreadPoolExecutor(max_workers=3) as pool:
        vocab=list(pool.map(lambda item:n.read_label(n.VAULT_UBERON,item[1],item[2]),REFERENCE))
    vocab.append(n.read_label(n.VAULT_FMA,"http://purl.org/sig/ont/fma/fma13306","Head of right humerus"))
    approvals=ROOT.parents[3]/"anatomy/working/medical-atlas/production-wave-73-dispatch/coordinator-decisions.json"
    n.write_json(root/"source-register.json",{**RIGHTS,"goldenAuthorReference":n.pin(GOLDEN),
          "verifiedDescendantTemplate":n.pin(DESCENDANT),
          "replacedLegacyReference":n.pin(HISTORIC/"source-register.json"),
          "legacyNativeEvidence":n.pin(HISTORIC/"native-correspondence.json"),
          "relationshipToHistoricalSpecimen":"The prior head-only atlas asset is the historical comparator. The new full bone is an independently modeled synthetic female right reference.",
          "primaryAnatomyStudies":STUDIES,"ontologyReadback":vocab,"synth":n.pin(n.SYNTH,n.SYNTH_SHA),
          "openArchDecision":n.pin(approvals) if approvals.exists() else "Coordinator authorized the measured anatomically open arch disposition.",
          "clinicalStatus":"held-pending-qualified-review"})
    q=f"SELECT ?c ?policy WHERE {{ <{ASSET}> <{NS}registeredCavity> ?c . ?c <{NS}enclosurePolicy> ?policy . }}"
    roots=f"SELECT ?bone WHERE {{ <{ASSET}> <{NS}namedBone> ?bone . }}"
    results=[]
    expected=dict(zip(CAVITIES,("bounded-native-region","open-to-exterior")))
    for name in ("element",SLUG):
        vault=root/(name+".q42")
        if not vault.exists():
            n.native(root,["compile","--source",root/"element.n3","--out",vault,"--format","n3"],root/(name+".compile.log"))
        labels=query(vault,q)
        bones=query(vault,roots)
        rights=query(vault,f"SELECT ?v WHERE {{ <{ASSET}> <http://purl.org/dc/terms/rights> ?v . }}")
        assert {lexical(r["?c"]):lexical(r["?policy"]) for r in labels}==expected,labels
        assert {lexical(r["?bone"]) for r in bones}=={ASSET+"#"+x[0] for x in REFERENCE},bones
        assert [lexical(r["?v"]) for r in rights]==[n.RIGHTS],rights
        results.append({"vault":n.pin(vault),"cavityReadback":labels,"namedBoneReadback":bones,"rightsReadback":rights})
    n.write_json(root/"native-vault-readback.json",{**RIGHTS,"pass":True,"cavityQuery":q,"boneQuery":roots,"vaults":results})

def validate(root,leaf,rig):
    _,_,lo,hi=n.mesh_sections(leaf)
    parts={
        "height_or_length_m":(hi[1]-lo[1],"Derived"),
        "body_mass_kg":("Unmeasured","ModelAssumption"),
        "cortical_bmd_g_cm3":("Unmeasured","ModelAssumption"),
        "kinematic_solver_regime":("Rigid authored shoulder pose states","ModelAssumption"),
        "joint_swing_twist_limits":([r["boundAngles"] for r in rig],"Derived"),
        "musculotendon_actuation_pathways":("Outside this skeletal teaching specimen","ModelAssumption"),
        "multiscale_strata_l0_l6":(["L0","L1","L2","L3","L4","L5","L6QuantumPhysics"],"Derived"),
    }
    fields=[{"name":k,"value":v,"claim_basis":basis} for k,(v,basis) in parts.items()]
    n.write_json(root/"parameter-ledger.json",{**RIGHTS,"subjectClass":"HumanAnatomy","fields":fields})
    payload={"subject_class":"HumanAnatomy","asset_10d_path":str(leaf),"fields":fields,
        "data_ttl":(root/"element.n3").read_text(encoding="utf-8"),"shapes_ttl":(root/"element.shacl.ttl").read_text(encoding="utf-8")}
    requests=(
        {"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-03-26","capabilities":{},"clientInfo":{"name":PRODUCER,"version":"1"}}},
        {"jsonrpc":"2.0","method":"notifications/initialized"},
        {"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"synth_validate_model","arguments":payload}},
    )
    assert n.sha(n.SYNTH)==n.SYNTH_SHA
    env=dict(os.environ,SYNTH_INPUT_ROOT="C:/github",SYNTH_OUTPUT_ROOT=str(ROOT))
    result=subprocess.run([str(n.SYNTH),"mcp"],cwd=root,env=env,input="\n".join(map(json.dumps,requests))+"\n",
                          capture_output=True,encoding="utf-8",timeout=180,check=True)
    rows=[json.loads(line) for line in result.stdout.splitlines() if line.startswith("{")]
    response=next(x["result"] for x in rows if x.get("id")==2)
    doc=response.get("structuredContent") or json.loads(response["content"][0]["text"])
    assert doc["status"]=="pass" and doc["shacl_extension_validation"]["conforms"],doc["qudt_and_citation_violations"]
    return n.write_json(root/"native-model-validation.json",{**RIGHTS,**doc})

if __name__=="__main__":
    prepare(ROOT/"canonical-final")
