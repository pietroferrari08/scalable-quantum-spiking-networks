"""Candidate handoff and pre-access validation for a later, explicit release."""

import argparse
from pathlib import Path
import re
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sqsn import confirmatory as con, extension_records as records, population as pop

HASH=re.compile(r"[a-f0-9]{64}\Z")


def candidate(summary_path):
    summary=records.read_json(summary_path)
    con.require(summary["status"]=="complete" and summary["cells"]==544 and summary["draws"]==16,
                "readiness evidence is incomplete")
    inputs=summary["source_files"].copy()
    for relative,digest in inputs.items():
        con.require(con.sha(relative)==digest,"executed source has changed")
    for path in ("scripts/phase04a_gate.py","scripts/phase04a_audit.py","scripts/phase03b_figures.py"):
        inputs[path]=con.sha(path)
    capacity=summary["resource"]
    return {
        "kind":"phase04a candidate only",
        "status":"awaiting supervisor authorization" if all(capacity[f"passes_{k}"] for k in ("time","ram","disk"))
            else "resource clearance outstanding",
        "candidate_only":True,"independent_access":False,"report":str(summary_path),
        "rehearsal_evidence_sha256":con.sha(summary_path),"source_files":inputs,
        "environment":summary["environment"],
        "design":{"replicates":16,"fit":1024,"independent_score":1024,"widths":[16,32,64,128],
                  "cells_per_draw":[list(x) for x in pop.ROSTER],"delays":[1,2,4,8],
                  "head_roster_sha256":con.canonical({f"{w}-{f}-{m}":sorted(con.head_roster(w,f,m),
                      key=str) for w,f,m in pop.ROSTER}),
                  "primary":{"name":"signed closure","formula":"G(16)-G(128), G=p accuracy-spike accuracy",
                    "network":128,"mode":"closed","terminal_shots":1,
                    "mask_count":{"16":4,"128":1},"arm_weights":{"C":0.5,"D":0.5},
                    "lag_weights":[0.25]*4,"two_sided_paired_t_df":15,"ci":0.95,
                    "bootstrap_count":20000,"bootstrap_address":con.BOOTSTRAP},
                  "guard":{"closure_lower_gt_pp":2,"spike_gain_lower_gt_pp":2,"probability_gain_lower_gt_pp":-2,
                           "positive_starting_gap_lower_gt_pp":0,"lag1_ceiling_ge_percent":95,
                           "lag1_count_excess_ge_pp":2,"lag1_both_correct_ge_percent":30,
                           "lag1_flip_excess_ge_pp":5,"lag1_strict_empirical_wins_ge":14,
                           "widening_upper_lt_pp":-2,"small_effect_strictly_inside_pp":[-2,2]}},
        "resource":{"overall_hours":72,"independent_ceiling_hours":6,"planning_guard_hours":2.159,
                    "single_worker":True,"family_or_single_job_limit_s":5400,
                    "project_disk_cap_bytes":6*2**30,"worker_tree_rss_cap_bytes":3*2**30,
                    "minimum_free_disk_bytes":12*2**30,
                    "archive_inclusive_forecast_bytes":capacity["project_peak_with_independent_forecast_bytes"]},
        "protected_release":{"authorization_sha256":None,"frozen_source_revision":None,
                             "independent_registration_sha256":None,
                             "independent_custodian":None,"access_root":None}}


def release_admission(candidate_path, supervisor_digest, authorization_path):
    """Validate authorization metadata before a later executor obtains a data handle.

    The digest must come from the separately authorized supervisor handoff.
    This check deliberately returns only metadata, never any independent inputs.
    """
    p=records.read_json(candidate_path)
    if p.get("status")!="awaiting supervisor authorization" or not supervisor_digest or not authorization_path:
        raise PermissionError("explicit confirmatory authorization is required before independent access")
    if not HASH.fullmatch(supervisor_digest) or con.sha(authorization_path)!=supervisor_digest:
        raise PermissionError("supervisor authorization fingerprint differs")
    release=records.read_json(authorization_path)
    if not (release.get("decision")=="authorize independent evaluation" and
            release.get("candidate_sha256")==con.sha(candidate_path) and
            HASH.fullmatch(str(release.get("independent_registration_sha256",""))) and
            re.fullmatch(r"[a-f0-9]{40}",str(release.get("frozen_source_revision",""))) and
            release.get("independent_custodian") and release.get("controlled_access_root")):
        raise PermissionError("authorization does not bind the study and independent registration")
    return release


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("summary",type=Path)
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    output=candidate(args.summary)
    records.write_json(args.output,output)
    try:
        release_admission(args.output,None,None)
    except PermissionError:
        return
    raise RuntimeError("admission did not reject the unapproved candidate")


if __name__=="__main__":
    main()
