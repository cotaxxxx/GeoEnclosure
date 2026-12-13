"""Post-run comparison of accepted initial reader indexes and completed rematch indexes.
No solver invocation or candidate input. Results are written only into a fresh path.
"""
import argparse
from pathlib import Path
import json
from pc import PLAN, REGIONS, SETTINGS, check, compare, read_rows, save, sha

# Only file hashes and byte lengths from initial_result / results / RESULT.json.
INDEX = {
  "physical_naive": [
    "b4d7fd1c0b4d68820bd60f95c3da28bc4573aee24abd4416e1f56bcf11b1d05b",
    1045560
  ],
  "physical_domain": [
    "e4b6bf63d0b25879dd85f2d14f9aa1d87b9ca8e66bbf7da1ad725d4306160e72",
    978085
  ],
  "physical_geo": [
    "521a193510a729d18f91b80af0cd6fba94570634673be3539947eb6b7fd9b0eb",
    1790930
  ],
  "global_naive": [
    "5b90ee36b182bfcf1643703c9b7a1aeaf57eaf0db40a7110581b9972df3046fa",
    828409
  ],
  "global_domain": [
    "176d268983d28d3e69bf3a10b0c7dffdaefec2fa47a005029e883a2686e41028",
    714952
  ],
  "global_geo": [
    "c304f8ba12259eb8dc4c36c709a1b523b7107010277c9196f52f4ebc8e3fdfc3",
    551033
  ]
}


def compare_runs(first, second):
    old, new = [json.loads((d/"RESULT.json").read_text()) for d in (first,second)]
    check(old["status"]==new["status"]=="READ_BACK", "incomplete")
    check(old["run"]["judge_execution"]==PLAN["old_execution"] and
          new["run"]["prereg"]==PLAN["approval"],"version mismatch")
    result = {}
    for region in REGIONS:
        for setting in SETTINGS:
            key = region+"_"+setting
            panels = []
            for src,doc in [(first,old),(second,new)]:
                idx=src/key/"reader"/"cells.csv"
                item=doc["regions"][region][setting]["reader"]
                check(sha(idx)==item["cells_sha256"],"reader index mismatch")
                if src==first:
                    check([sha(idx),item["ledger_bytes"]]==INDEX[key],"unexpected initial index")
                panels.append(read_rows(idx,item["ledger_bytes"]))
            result[key]=compare(*panels,"v1","v2")
    return result


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for name in ("first","second","output"):
        p.add_argument(name,type=Path)
    args=p.parse_args()
    comps=compare_runs(args.first,args.second)
    hold=any(c["conflicts"] for c in comps.values())
    save(args.output,{"initial_result":PLAN["initial_result"],"status":"HOLD" if hold else "READ_BACK",
                      "pairs":comps})
    check(not hold,"different k on a shared cell")
