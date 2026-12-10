"""Produce certificates for the full parameter sweep and six fixed mass checks."""
import argparse
import re
from pathlib import Path
import forward
from campaign import run
from entry import verify
from exact import CFG,manifest,require
from runtime import archive_run


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("out",type=Path)
    ap.add_argument("--execution-approval",required=True)
    args=ap.parse_args()
    require(re.fullmatch("[a-f0-9]{40}",args.execution_approval) and args.execution_approval!=CFG["ruling"],
            "separate Judge execution approval required")
    manifest("SHA256SUMS.txt")
    require(verify()["status"]=="PASS","stored entry gate")
    result=archive_run(args.out,{"approval":args.execution_approval},lambda emit:
                       run(forward,["global",*CFG["production"]],CFG["caps"]["solver"],emit))
    return 0 if result["status"]=="COVERED" else 2


if __name__=="__main__":
    raise SystemExit(main())
