"""Read-only check of the sole measurement. Does not launch any executable."""
import hashlib
import json
from pathlib import Path
import entry

def digest(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def check_saved():
    entry.check(digest(entry.RAW) == "03b1615118af72a7152400475a71d7c6eb81e39216e4ec703b0dd552d15d0d84", "sole record")
    entry.check(digest("original/FROZEN.sha256") == "74b79d32c5feeee6d8b4a8ef5cd626e8ba90e6add4be5572a7e07e2fb390b367","prior manifest")
    entry.check(digest("entry_results/FAILED.txt") == "8f428621173cf3970f719078e3c37fe8375dad4db7330e6d88b009e34a46ddb9","retained stop")
    entry.check(Path("entry_results/entry.once").is_file(), "entry marker")
    for line in Path("original/FROZEN.sha256").read_text().splitlines():
        expected,name=line.split("  ")
        path="original/"+name if name=="entry.py" else name
        entry.check(digest(path)==expected, path)
    old=Path("original/entry.py").read_text()
    new=old.replace("v = Fraction(s)",'v = Fraction(1, 2**14) if s == "2^-14" else Fraction(s)')
    entry.check(old!=new and new==Path("entry.py").read_text(),"only radius parser may differ")
    entry.check(entry.rational("2^-14")==entry.rational("1/16384"), "radius parser")
    return entry.verify()

if __name__=="__main__":
    print(json.dumps(check_saved(), indent=2))
