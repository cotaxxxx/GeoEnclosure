"""Run one registered smoke selection or, on Dig after approval, one full model."""
import argparse
import csv
from datetime import datetime, timezone
import io
import json
from pathlib import Path
import platform
import sys
import tempfile
from time import perf_counter

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1] / "package")]
from geoenclosure import cover, enclose as en
from declarations import MODELS, PRECISION, registered, smoke_cells
from kernel import Geometry, certify
from records import COLUMNS, bounds, csv_row, line, metadata
from rules import invariant, require
from verify import manifest, verify


def write_new(path, data):
    with path.open("xb") as stream:
        stream.write(data)


def run(args):
    out = args.out.resolve()
    if out.exists():
        raise FileExistsError(out)
    if args.mode == "full":
        require(args.operator == "Dig", "only Dig on the research PC after Judge approval")
    else:
        require(args.operator is None, "operator flag belongs to full mode")
    header, raw = registered(args.model, args.backend)
    meta = metadata(args.mode, args.model, args.backend, raw, args.judge_execution)
    chosen = set(smoke_cells()) if args.mode == "smoke" else None
    target = len(chosen) if chosen is not None else 4096
    out.parent.mkdir(parents=True, exist_ok=True)
    csv_text = io.StringIO(newline="")
    writer = csv.writer(csv_text, lineterminator="\n")
    writer.writerow(COLUMNS)
    seen = set()
    kernel_seconds = 0.0

    with en.precision(PRECISION, backend=args.backend), tempfile.TemporaryDirectory(
            dir=out.parent, prefix=".rotor-") as tmp:
        geo = Geometry(args.model)
        start_utc = datetime.now(timezone.utc).isoformat()
        start = perf_counter()
        pending = Path(tmp)/"angles.jsonl"
        with pending.open("xb") as transcript:
            transcript.write(line(meta))

            def classify(domain):
                nonlocal kernel_seconds
                i, a, j, b = bounds(domain)
                if chosen is not None and not any(i <= x < a and j <= y < b for x, y in chosen):
                    return cover.UNDECIDED("INCOMPLETE")
                if a-i > 1:
                    return cover.SPLIT(0)
                if b-j > 1:
                    return cover.SPLIT(1)
                key = i, j
                require(a-i == b-j == 1 and key not in seen and
                        (chosen is None or key in chosen), "unregistered or duplicate cell")
                seen.add(key)
                before = perf_counter()
                record = certify(geo, domain)
                kernel_seconds += perf_counter()-before
                transcript.write(line(dict(i=i, j=j, **record)))
                writer.writerow(csv_row(i, j, record))
                if len(seen) % 64 == 0 or len(seen) == target:
                    print(f"{len(seen)}/{target}   {perf_counter()-start:.3f} s", flush=True)
                if record["counts"] is None:
                    return cover.UNDECIDED(record["reason"])
                invariant(record["counts"])
                return cover.DECIDED("roots="+str(sum(record["counts"])))

            summary = cover.run(header, classify, out=out)
        elapsed = perf_counter()-start
        require(len(seen) == target and summary.excluded.leaves == 0 and
                summary.calls == 2*summary.total.leaves-1, "incomplete outer traversal")
        pending.rename(out/"angles.jsonl")
    write_new(out/"cells.csv", csv_text.getvalue().encode())
    timing = dict(started_utc=start_utc, cover_seconds=elapsed,
                  cell_seconds=kernel_seconds, python=platform.python_version(),
                  platform=platform.platform(), mode=args.mode,
                  backend=args.backend, model=args.model)
    write_new(out/"timing.json", line(timing))
    before = perf_counter()
    stats = verify(out)
    result = dict(status="PASS", stats=stats, verification_seconds=perf_counter()-before)
    write_new(out/"verification.json", line(result))
    write_new(out/"SHA256SUMS.txt", manifest(out))
    print(json.dumps(dict(timing=timing, **result), sort_keys=True), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("smoke", "full"), default="smoke")
    parser.add_argument("--model", choices=MODELS, required=True)
    parser.add_argument("--backend", choices=("stdlib", "arb"), required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--operator", choices=("Dig",))
    parser.add_argument("--judge-execution", help="40 hexadecimal digits of the execution approval")
    run(parser.parse_args())
