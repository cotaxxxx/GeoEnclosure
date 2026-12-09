"""Amended reader. All sign proofs use this reader's graph on closed X boxes."""
import argparse
import json
import subprocess
import sys
import time
from fractions import Fraction as F
from pathlib import Path

from arithmetic import K, V, bounds, iv, unpack
from entry import CFG, dump
from reader import exact, need
from reader_fields import evaluate
from reader_sources import ORIGINAL_MANIFEST, REGISTERED, ROOT, SOURCE_COMMIT, registered_inputs

MAX_DEPTH = 4
MAX_CALLS = CFG["resource_estimate"]["reader_calls"]
TAGS = {"LOW", "RISING", "FALLING", "CONCAVE"}

def overlaps(a, b):
    return a.l <= b.u and b.l <= a.u

def coordinates(row):
    l, r = map(exact, row["X"])
    need(l <= r, "reversed X")
    return l, r

class Replay:
    def __init__(self, kernel=evaluate):
        self.kernel = kernel
        self.calls = 0
        self.depth = 0
        self.split_count = 0
        self.proofs = []
        self.position = {}

    def call(self, x, h, full):
        need(self.calls < MAX_CALLS, "reader1 kernel call limit")
        self.calls += 1
        return self.kernel(x, h, full)[0]

    def graph(self, l, r):
        x = bounds(l, r)
        c = iv(F(1, 2))
        for _ in range(CFG["graph_iterations"]):
            image = self.call(x, c, False).clip(V(0, K))
            center = image.mid()
            stable = abs(center.l - c.l) <= K // 2**40
            c = center
            if stable:
                break
        image = self.call(x, c, False)
        radius = 2 * max(abs(image.l - c.l), abs(image.u - c.u))
        h = V(max(0, c.l - radius), min(K, c.u + radius))
        return h, self.call(x, h, True)

    def original(self, row):
        h, fields = self.graph(*coordinates(row))
        need(overlaps(h, unpack(row["h"])), "disjoint graph enclosures")
        for key, value in fields.items():
            need(overlaps(value, unpack(row["fields"][key])), f"disjoint {key} enclosures")
        return fields

    def prove_leaf(self, line, l, r, tag, anchor, in_hull, parent_fields):
        need(tag in TAGS, f"unknown leaf tag {tag}")
        proof = {"line": line, "X": [str(l), str(r)], "tag": tag, "concavity_required": in_hull,
                 "boxes": [], "status": "UNCONFIRMED"}
        self.proofs.append(proof)

        def visit(a, b, path, fields=None):
            self.depth = max(self.depth, len(path))
            self.position = {"line": line, "path": path, "X": [str(a), str(b)]}
            node = {**self.position, "status": "UNCONFIRMED"}
            proof["boxes"].append(node)
            if fields is None:
                _, fields = self.graph(a, b)
            value = fields[{"LOW": "mu", "RISING": "tangent", "FALLING": "tangent",
                            "CONCAVE": "curvature"}[tag]]
            # Each margin must be strictly positive throughout the whole box.
            if tag == "LOW":
                margin = V(anchor, anchor) - value
            elif tag == "RISING":
                margin = value
            else:
                margin = -value
            margins = {tag: margin}
            if in_hull:
                margins["CONCAVE"] = -fields["curvature"]
            node["margins"] = {k: v.pack() for k, v in margins.items()}
            if all(v.l > 0 for v in margins.values()):
                node["status"] = "PROVED"
                return margins
            need(all(v.u > 0 for v in margins.values()), f"strict condition impossible: {tag}")
            need(len(path) < MAX_DEPTH, f"reader subdivision depth limit: {tag}")
            mid = exact((a + b) / 2)
            need(a < mid < b, "cannot split X")
            node["status"] = "SPLIT"
            self.split_count += 1
            left = visit(a, mid, path + "0")
            right = visit(mid, b, path + "1")
            return {k: V(min(v.l, right[k].l), max(v.u, right[k].u)) for k, v in left.items()}

        proven = visit(l, r, "", parent_fields)
        proof["margins"] = {k: v.pack() for k, v in proven.items()}
        proof["status"] = "PROVED"

def value_certificate(x, fields, published):
    mu, y = fields["mu"], fields["y"]
    need(mu.l > 0, "nonpositive maximum")
    z = bounds(*x)
    distance = (4 / (3 * mu)).root(3)
    values = {"mu": mu, "a2/a1": y.root(2), "a3/a1": z.root(2), "d/Rprime": distance}
    for key, square in (("a2/a1", y), ("a3/a1", z)):
        root = values[key]
        need(root.l**2 <= square.l*K and root.u**2 >= square.u*K, f"invalid square for {key}")
    need(3*mu.u*distance.l**3 <= 4*K**4 <= 3*mu.l*distance.u**3, "invalid distance cube")
    for key, v in values.items():
        claim = unpack(published[key])
        need(claim.l <= v.l <= v.u <= claim.u, f"reader range outside published {key}")
        need(F(claim.u - claim.l, K) <= F(CFG["desired_width"]), f"published width for {key}")

def audit(replay, rows, result):
    need(result["status"] == "COVERED", "incomplete producer result")
    rows = list(rows)
    candidates = [coordinates(row) for row in rows if row["role"] == "node" and row["tag"] == "CONCAVE"]
    need(bool(candidates), "no concave candidate")
    first = min(l for l, _ in candidates)
    last = max(r for _, r in candidates)
    lo, hi = map(F, CFG["core"])
    count = CFG["initial_slabs"]
    step = (hi - lo) / count
    stack = [(j, "", lo+j*step, lo+(j+1)*step) for j in reversed(range(count))]
    anchor = None
    slopes = {}
    final = None
    visited = summed = 0
    for line, row in enumerate(rows, 1):
        l, r = coordinates(row)
        replay.position = {"line": line, "X": [str(l), str(r)], "path": ""}
        calls = row["calls"]
        need(type(calls) is int and 2 <= calls <= 42, "producer graph count")
        summed += calls
        role = row["role"]
        need(final is None, "data after maximum")
        fields = replay.original(row)
        if role == "anchor":
            need(line == 1 and l == r == F(CFG["anchor"]), "anchor")
            anchor = fields["mu"].l
            need(F(anchor, K) > F(CFG["tail_ceiling"]), "tails not excluded")
        elif role == "node":
            need(anchor is not None and stack, "unexpected node")
            j, path, a, b = stack.pop()
            need((row["index"], row["path"], l, r) == (j, path, a, b), "partition")
            visited += 1
            need(visited <= CFG["max_visits"], "producer visit limit")
            tag = row["tag"]
            if tag == "SPLIT":
                need(len(path) < CFG["max_depth"], "producer split depth")
                mid = (l+r)/2
                stack.extend(((j, path+"1", mid, r), (j, path+"0", l, mid)))
            else:
                replay.prove_leaf(line, l, r, tag, anchor, l < last and first < r, fields)
        elif role == "slope":
            need(not stack and l == r, "slope order")
            sg = fields["tangent"].sign()
            old = unpack(row["fields"]["tangent"]).sign()
            need(not old or sg == old, "unconfirmed slope witness")
            slopes[l] = sg
        elif role == "maximum":
            need(not stack and [str(l), str(r)] == result["X"], "maximum interval")
            final = (l, r, fields)
        else:
            raise ValueError(f"unknown role {role}")
    need(anchor is not None and not stack and final is not None, "incomplete ledger")
    need(visited == result["visited"], "producer visit count")
    need(summed == result["calls"] <= CFG["resource_estimate"]["solver_calls"], "producer call count")
    l, r, fields = final
    need(first <= l < r <= last and r-l <= F(CFG["root_bracket_width"]), "final bracket")
    for x, sign in ((first, 1), (last, -1), (l, 1), (r, -1)):
        need(slopes.get(x) == sign, "missing independent endpoint sign")
    value_certificate((l, r), fields, result["bounds"])
    return {"status": "VERIFIED", "bounds": result["bounds"]}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("run", type=Path)
    ap.add_argument("report", type=Path)
    args = ap.parse_args()
    if args.report.exists() or args.report.resolve().is_relative_to(args.run.resolve()):
        ap.error("use a fresh report outside the registered run")
    subprocess.run(["sha256sum", "--quiet", "-c", "SHA256SUMS.txt"], cwd=ROOT, check=True)
    replay = Replay()
    started = time.process_time()
    try:
        data = registered_inputs(args.run)
        ident = json.loads(data["identity.json"])
        result = json.loads(data["result.json"])
        need(ident["source_manifest"] == ORIGINAL_MANIFEST, "producer source identity")
        need(result["ledger_sha256"] == REGISTERED["ledger.jsonl"], "producer ledger binding")
        report = audit(replay, map(json.loads, data["ledger.jsonl"].splitlines()), result)
    except (ValueError, ArithmeticError, OSError, KeyError, IndexError, TypeError) as ex:
        report = {"status": "UNCONFIRMED", "reason": str(ex), "position": replay.position}
    report.update(reader="reader1", source_commit=SOURCE_COMMIT, grade=CFG["grade"],
                  input_sha256=REGISTERED, reader_calls=replay.calls, call_limit=MAX_CALLS,
                  max_extra_depth=replay.depth, depth_limit=MAX_DEPTH, splits=replay.split_count,
                  leaves=replay.proofs, cpu=time.process_time()-started)
    dump(args.report, report)
    print(json.dumps({k: v for k, v in report.items() if k != "leaves"}))
    return 0 if report["status"] == "VERIFIED" else 2

if __name__ == "__main__":
    sys.exit(main())
