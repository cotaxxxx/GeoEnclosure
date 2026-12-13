"""Read-only check of the sole measurement. Does not launch any executable."""
import hashlib
import json
from pathlib import Path
import entry

def digest(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def check_archive():
    entry.check(digest(entry.RAW) == "03b1615118af72a7152400475a71d7c6eb81e39216e4ec703b0dd552d15d0d84", "sole record")
    entry.check(digest("original/FROZEN.sha256") == "74b79d32c5feeee6d8b4a8ef5cd626e8ba90e6add4be5572a7e07e2fb390b367","prior manifest")
    entry.check(digest("entry_results/FAILED.txt") == "8f428621173cf3970f719078e3c37fe8375dad4db7330e6d88b009e34a46ddb9","retained stop")
    entry.check(Path("entry_results/entry.once").is_file(), "entry marker")
    previous = Path("previous")
    prior = previous / "FROZEN.sha256"
    entry.check(digest(prior)=="3bb16f2e97ed8ab076895401ef6121ee57516438045159ee813a6fab29ac62c2", "two-setting manifest")
    old_manifest = Path("original/FROZEN.sha256").read_text()
    entry.check(prior.read_text()==old_manifest.replace("  entry.py\n","  original/entry.py\n"), "relocation")
    # Only these paths changed in the new freeze. Validate the original input
    # values used by the read-only verifier as well as the previous file bytes.
    archived = {"PLAN_INPUTS.json","CODE_NOTES.md","model.hpp","primary.cpp","pc.py","smoke.py","tests.cpp"}
    base = json.loads((previous/"PLAN_INPUTS.json").read_text())
    for field in ("entry","height","discovery"):
        entry.check(base[field]==entry.PLAN[field], field)
    for line in old_manifest.splitlines():
        expected,name=line.split("  ")
        path="original/"+name if name=="entry.py" else name
        if name in archived:
            path=previous/name
        entry.check(digest(path)==expected, str(path))
    old=Path("original/entry.py").read_text()
    new=old.replace("v = Fraction(s)",'v = Fraction(1, 2**14) if s == "2^-14" else Fraction(s)')
    entry.check(old!=new and new==Path("entry.py").read_text(),"only radius parser may differ")
    entry.check(entry.rational("2^-14")==entry.rational("1/16384"), "radius parser")


def check_saved():
    check_archive()
    return entry.verify()

if __name__=="__main__":
    print(json.dumps(check_saved(), indent=2))
