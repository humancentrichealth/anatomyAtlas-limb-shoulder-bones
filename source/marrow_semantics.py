# Copyright (c) 2026 Timothy Charles Holborn
# CC BY-NC-ND 4.0 https://creativecommons.org/licenses/by-nc-nd/4.0/
"""Marrow occupancy, regional skeletal strata and fictional calibrated-role metadata."""
import json
from marrow import OLD,CANON,OCCUPANCY,STRATA,BONE_VALUES
from author import ASSET,CAVITIES,NS,SLUG
from physical import RIGHTS
from semantics import query,lexical
import native_pipeline as n

STRATA_DESCRIPTIONS={
 "periosteum":"External investing surface correspondence. The original native bone surface locates this conceptual tissue boundary.",
 "cortical_diaphysis":"Cortical envelope along the diaphysis outside the medullary boundary.",
 "trabecular_metaphysis":"Metaphyseal trabecular tissue role near the ends of the shaft, with continuous geometry retained.",
 "endosteal_medullary_cavity":"Endosteal boundary of the medullary canal. The osteological cavity is occupied by marrow in vivo.",
}

def iri(fragment):
    return f"<{ASSET}#{fragment}>"

def prepare():
    root=CANON
    graph=(OLD/"element.n3").read_text(encoding="utf-8").rstrip()+"\n"
    med=f"<{CAVITIES[0]}>"
    graph+=f'{med} a:compartmentOccupancy "{OCCUPANCY}" .\n'
    graph+=f'{med} a:containsInVivo a:BoneMarrow .\n'
    for layer in STRATA:
        node=iri("humeral-stratum-"+layer)
        graph+=f'{iri("humerus")} a:hasOsseousStratum {node} .\n'
        graph+=f'{node} a a:OsteologicalStratum ; a:stratumKey "{layer}" ; a:localAnatomicalScope "{STRATA_DESCRIPTIONS[layer]}" .\n'
    graph+=f'{med} a:hasOsseousStratum {iri("humeral-stratum-endosteal_medullary_cavity")} .\n'
    for name,(bmd,bvtv,bone) in BONE_VALUES.items():
        node=iri(name)
        graph+=f'{node} a a:SKL2BoneDensityTeachingParameters ; a:specimenBone {iri(bone)} .\n'
        graph+=f'{node} a:cortical_bmd_mg_cm3 "{bmd}"^^<http://www.w3.org/2001/XMLSchema#decimal> .\n'
        graph+=f'{node} a:trabecular_bv_tv "{bvtv}"^^<http://www.w3.org/2001/XMLSchema#decimal> .\n'
        graph+=f'{node} a:parameterEvidenceStatus "fictional-teaching-values-no-patient-inference" .\n'
    n.write_text(root/"element.n3",graph)
    shacl=(OLD/"element.shacl.ttl").read_text(encoding="utf-8").rstrip()+"\n"
    shacl+=f"""a:ClosedShape sh:property a:OsteologicalOccupancyProperty .
a:OsteologicalOccupancyProperty a sh:PropertyShape ; sh:path a:compartmentOccupancy ; sh:minCount 1 ; sh:hasValue "{OCCUPANCY}" .
"""
    n.write_text(root/"element.shacl.ttl",shacl)
    shex=(OLD/"element.shex").read_text(encoding="utf-8").rstrip()+"\n"
    shex+=f'<MarrowOccupiedCanal> {{ a:compartmentOccupancy ["{OCCUPANCY}"] ; a:hasOsseousStratum IRI }}\n'
    n.write_text(root/"element.shex",shex)
    notes=(OLD/"species.md").read_text(encoding="utf-8").rstrip()+"\n"
    notes+="""

## Osteological compartment and strata

The medullary field describes the bony boundary of an osteological canal. Bone marrow occupies that compartment in vivo. The periosteum, cortical diaphysis, trabecular metaphysis and endosteal medullary cavity are distinct anatomical roles. The geometry and distance fields remain unchanged. The packed SKL2 clavicular, scapular and humeral joint records carry fictional teaching values for cortical bone mineral density in mg/cm³ and trabecular bone volume fraction. Those values support data readback and provide no patient inference.
"""
    n.write_text(root/"species.md",notes)
    manifest=(OLD/"manifest.q42.yaml").read_text(encoding="utf-8").rstrip()+"\n"
    manifest+=f'''osteologicalCanal:
  compartmentOccupancy: "{OCCUPANCY}"
  osseousStrata: [periosteum, cortical_diaphysis, trabecular_metaphysis, endosteal_medullary_cavity]
  boneParameters: "Fictional teaching values in the native SKL2, no patient inference"
'''
    n.write_text(root/"manifest.q42.yaml",manifest)
    source=json.loads((OLD/"source-register.json").read_bytes())
    n.write_json(root/"source-register.json",{**source,"priorAcceptedNativePrimary":n.pin(OLD/"export"/(SLUG+".10d")),
          "changes":"Anatomical occupancy, bone strata, packed teaching metadata and stricter direct-primary native pick. Geometry and native signed field retained byte-identically.",
          "boneMetadataProvenance":"Fictional teaching values, fully labeled. The prior anatomical study citations provide qualitative morphology context only."})
    results=[]
    for name in ("element",SLUG):
        vault=root/(name+".q42")
        if not vault.exists():
            n.native(root,["compile","--source",root/"element.n3","--out",vault,"--format","n3"],root/(name+".compile.log"))
        q1=f"SELECT ?v WHERE {{ {med} <{NS}compartmentOccupancy> ?v . }}"
        q2=f"SELECT ?stratum ?key WHERE {{ {iri('humerus')} <{NS}hasOsseousStratum> ?stratum . ?stratum <{NS}stratumKey> ?key . }}"
        q3=f"SELECT ?joint ?bmd ?fraction ?claim WHERE {{ ?joint <{NS}cortical_bmd_mg_cm3> ?bmd . ?joint <{NS}trabecular_bv_tv> ?fraction . ?joint <{NS}parameterEvidenceStatus> ?claim . }}"
        occupancy,strata,density=(query(vault,q) for q in (q1,q2,q3))
        assert [lexical(x["?v"]) for x in occupancy]==[OCCUPANCY],occupancy
        assert {lexical(x["?key"]) for x in strata}==set(STRATA) and len(strata)==4,strata
        for x in density:
            joint=lexical(x["?joint"]).split("#")[-1]
            bmd,bvtv,_=BONE_VALUES[joint]
            assert float(lexical(x["?bmd"]))==bmd and float(lexical(x["?fraction"]))==bvtv,x
            assert lexical(x["?claim"])=="fictional-teaching-values-no-patient-inference"
        assert len(density)==3,density
        results.append({"vault":n.pin(vault),"occupancy":occupancy,"strata":strata,"SKL2BoneValues":density})
    n.write_json(root/"native-vault-readback.json",{**RIGHTS,"pass":True,"compartmentOccupancy":OCCUPANCY,"strata":STRATA,
             "priorVerifiedSupport":n.pin(OLD/"native-vault-readback.json"),"nativeVaults":results})

if __name__=="__main__":
    prepare()
