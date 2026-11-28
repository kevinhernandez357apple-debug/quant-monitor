"""Confronto delle traiettorie economiche su sei scenari, nuovi job vs checkpoint 139 e fra nuovi job."""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import gzip
from itertools import combinations, product
import json
import math
from pathlib import Path
import sqlite3

from .astra_controls import G009, G088, ROLES, ROOT, atomic_json, sha
from .funding_check import digest

TAGS = ("base-500","base-0","adverse-500","adverse-0","neutral-500","neutral-0")
FILL_FIELDS = ("fill_time","qty","position","bid","ask","fill","commission","slippage","spread","spread_stress","nav")


def prefilter(result):
    """Necessary (not sufficient) conditions for economic identity in every scenario."""
    sizes, amounts = [], []
    if set(result["scenarios"]) != set(TAGS):
        raise ValueError("Il job non contiene i sei scenari GOLD")
    for tag in TAGS:
        s=result["scenarios"][tag]
        for role in ROLES:
            summary=s[role]["summary"]
            sizes.extend((summary["executions"],summary["position_oz"]))
            amounts.extend((summary["final"],summary["contributed"],summary["residual_cash"],summary["turnover"]))
            amounts.extend(summary["costs"][n] for n in ("commission","slippage","spread","funding","spread_stress"))
    return tuple(sizes), amounts


def book_fingerprints(directory, job):
    result={}
    for tag in TAGS:
        path=directory/job/(tag+".json.gz")
        with gzip.open(path,"rt") as source:
            data=json.load(source)
        tagdata={}
        for role in ROLES:
            b=data[role]
            trades=b["trades"]
            tagdata[role]=dict(
                fills=sha([[r[k] for k in FILL_FIELDS] for r in trades]),
                quantities_and_positions=sha([[r["fill_time"],r["qty"],r["position"]] for r in trades]),
                costs_per_fill=sha([[r["commission"],r["slippage"],r["spread_stress"],r["spread"]] for r in trades]),
                funding=sha(b["funding"]),external_flows=sha([x[:2] for x in b["flows"]]),
                flow_valuations=sha(b["flows"]),daily_nav_flow_units=sha(b["curve"]),
                order_metadata=sha([[r["reason"],r["decision_time"]] for r in trades]))
        result[tag]=dict(sha256=digest(path),accounts=tagdata)
    return result


def compare_signatures(first,second):
    different=[]; metadata_different=[]
    for tag in TAGS:
        for role in ROLES:
            a=first[tag]["accounts"][role]; b=second[tag]["accounts"][role]
            for name in a:
                if a[name]!=b[name]:
                    (metadata_different if name=="order_metadata" else different).append([tag,role,name])
    return different,metadata_different


def census(root):
    base_path=root/"verifiche/astra/baseline-ordini.json"
    before=json.loads(base_path.read_text())
    if len(before)!=139:
        raise ValueError("Atteso il checkpoint iniziale di 139 risultati")
    with sqlite3.connect((root/"queue.sqlite3").as_uri()+"?mode=ro",uri=True) as db:
        db.execute("BEGIN")
        allrows=list(db.execute("SELECT alias,id,status,version,artifact FROM jobs ORDER BY alias,id"))
        prepared=list(db.execute("SELECT alias,stage,tranche FROM proposals ORDER BY alias"))
    records={row[0]:row for row in allrows if row[4]}
    if len(records)!=sum(1 for row in allrows if row[4]):
        raise ValueError("ID logico duplicato nel registro di esecuzioni finite")
    if any(a not in records or records[a][1]!=b["job"] for a,b in before.items()):
        raise ValueError("Insieme di riferimento alterato")
    new=sorted(set(records)-set(before))
    old=sorted(before)
    waiting={a:s for a,s,tranche in prepared if a not in records}
    statuses={r[0]:r[2] for r in allrows}
    wait_states=Counter(statuses[a] if a in statuses else s for a,s in waiting.items())
    checks={}; provenance={}
    for a,(_,job,status,version,path) in records.items():
        result=json.loads(Path(path).read_text())
        if (result["id"],result["config"],result["source_release"]) != (job,a,version):
            raise ValueError("Risultato estraneo alla chiave "+a)
        checks[a]=prefilter(result)
        provenance[a]=dict(job=job,version=version,status=status,result_sha256=digest(Path(path)))
    cache={}
    matching=[]; rejected_candidates=[]
    stats={}
    parent={x:x for x in records}
    def rep(a):
        while parent[a]!=a:
            parent[a]=parent[parent[a]]
            a=parent[a]
        return a
    for phase,pairs in (("new_vs_historical",product(new,old)),("new_vs_new",combinations(new,2)),
                        ("historical_vs_historical",combinations(old,2))):
        n=screened=full=exact=0
        for a,b in pairs:
            n+=1
            ia,na=checks[a];ib,nb=checks[b]
            if ia!=ib or any(not math.isclose(x,y,rel_tol=1e-11,abs_tol=1e-6) for x,y in zip(na,nb,strict=True)):
                screened+=1
                continue
            full+=1
            for k in (a,b):
                if k not in cache:
                    cache[k]=book_fingerprints(root/"jobs",records[k][1])
            diff,meta=compare_signatures(cache[a],cache[b])
            row=dict(first=a,second=b,phase=phase,order_metadata_differences=meta)
            if diff:
                rejected_candidates.append(dict(row,first_nonmatching_fields=diff))
            else:
                exact+=1
                matching.append(row)
                parent[rep(a)]=rep(b)
        stats[phase]=dict(denominator_pairs=n,rejected_by_summary=screened,full_six_scenario_ledger_pairs=full,
                          equal_economic_paths=exact)
    groups=defaultdict(list)
    for a in records:
        groups[rep(a)].append(a)
    all_groups=[sorted(v) for v in groups.values()]
    groups=[v for v in all_groups if any(x in new for x in v)]
    new_against_prior={p["first"] for p in matching if p["phase"]=="new_vs_historical"}
    requested={a for a,s,tranche in prepared if 1<=tranche<=5}
    requested_ready=requested.intersection(new)
    request_scope=dict(registered=len(requested),completed=len(requested_ready),reference_jobs=len(old),
                       complete=len(requested)==40 and len(requested_ready)==40,
                       pairs_against_prior=len(requested_ready)*len(old),
                       internal_pairs=len(requested_ready)*(len(requested_ready)-1)//2,
                       equal_pairs_against_prior=sum(r["first"] in requested_ready and r["phase"]=="new_vs_historical" for r in matching),
                       equal_pairs_within_cycle=sum(r["first"] in requested_ready and r["second"] in requested_ready for r in matching),
                       completed_aliases=sorted(requested_ready),missing_aliases=sorted(requested-requested_ready))
    positive={}
    cases=(("G088-CTRL-TELESCOPIC-LF",G088),("G097-CTRL-NOH1-LF",G009))
    for alias,ref in cases:
        detail=book_fingerprints(root/"verifiche/astra-controlli",alias)
        original=book_fingerprints(root/"jobs",ref)
        different, metadata=compare_signatures(detail,original)
        if different:
            raise ArithmeticError("Le equivalenze storiche di controllo non vengono riconosciute")
        positive[alias]=dict(paired_job=ref,identical_all_six_scenarios=True,order_metadata_differences=metadata)
    result=dict(utc=datetime.now(timezone.utc).isoformat(),implementation_sha256=digest(Path(__file__)),
                baseline_sha256=digest(base_path),prior_count=len(old),completed_new_count=len(new),
                completed_job_count=len(records),prepared_proposals_count=len(prepared),
                awaiting_or_failed_count=len(waiting),awaiting_or_failed_by_state=dict(wait_states),
                all_registered_proposals_have_results=not waiting,not_yet_in_economic_comparison=sorted(waiting),
                scenarios=list(TAGS),unit="Each completed job counted once. Six paired cases, two accounts each.",
                method="Necessary prefilter on executed quantity count/final position and six-scenario final NAV, residual cash, contributions, turnover and costs (1e-6 USD absolute / 1e-11 relative). Every surviving pair requires identical SHA-256 of ordered economic arrays in both books and all six scenarios. Includes every quote/fill amount and position, costs per fill, financing, flows and valuation, daily NAV and units. Raw decision timestamps and reason labels are compared separately. Different equal-target schedule may produce identical fills only in this sample.",
                exclusions="Historical-vs-historical pairs are shown as a separate denominator. Separate G088/G097/G105 replication controls are not scheduled jobs. No claim of future equality or independent statistical hypotheses. Order metadata for unfilled opportunities is available in the separate preregistration. Recalculation replaces the snapshot and never appends a repeated pair.",
                positive_controls_outside_denominator=positive,requested_40=request_scope,comparisons=stats,pairs_equal=matching,prefilter_candidates_with_distinct_books=rejected_candidates,
                all_pairs_count=sum(row["denominator_pairs"] for row in stats.values()),
                historical_multi_alias_paths=[v for v in all_groups if len(v)>1 and all(x in old for x in v)],
                new_job_aliases_matching_prior=sorted(new_against_prior),
                new_unique_paths_without_prior=sum(all(x in new for x in v) for v in groups),
                multi_alias_paths_involving_new=[v for v in groups if len(v)>1],provenance=provenance,
                detail_digests=cache)
    atomic_json(root/"verifiche/astra/equivalenze-economiche.json",result)
    return result


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root",type=Path,default=ROOT)
    report=census(cli.parse_args().root)
    print(report["completed_new_count"],report["comparisons"],"not complete:",report["awaiting_or_failed_count"])
