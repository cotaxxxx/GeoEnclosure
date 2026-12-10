"""Independently solve from the unit chart before comparing with producer claims."""
import argparse
from collections import defaultdict
import json
from pathlib import Path
import reverse
from campaign import run
from exact import CFG,ROOT,digest,manifest,read,require
from runtime import archive_run


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("source",type=Path)
    ap.add_argument("out",type=Path)
    args=ap.parse_args()
    require(not args.out.resolve().is_relative_to(args.source.resolve()),"separate output")
    manifest("SHA256SUMS.txt")
    def check(emit):
        ledger=args.source/"ledger.jsonl"
        result=read(args.source/"result.json")
        require(read(args.source/"identity.json")["bundle_manifest"]==digest(ROOT/"SHA256SUMS.txt"),"bundle identity")
        require(digest(ledger)==result["ledger_sha256"],"ledger digest")
        tasks=["global",*CFG["production"]]
        rows=defaultdict(list)
        with ledger.open() as f:
            for line in f:
                row=json.loads(line)
                require(row["task"] in tasks,"unexpected task")
                rows[row["task"]].append(row)
        return run(reverse,tasks,CFG["caps"]["reader"],emit,True,result,rows)
    result=archive_run(args.out,{"source":str(args.source)},check)
    return 0 if result["status"]=="VERIFIED" else 2


if __name__=="__main__":
    raise SystemExit(main())
