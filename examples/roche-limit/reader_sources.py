"""Read-only binding of the reader amendment to the original solver output."""
import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SOURCE_COMMIT = "73d5b756fe31c9410c3104e3f466f809c16948ad"
ORIGINAL_ARCHIVE = "95d3f530ec8108c14dd5fc97635bec71c18a993fbeea0bae0fd1296389f8224d"
ORIGINAL_MANIFEST = "f5e93f348727f8b8de3a76fe95238e2b6e0e0476faf602a7e7b4ef95f4d1496d"
REGISTERED = {
    "identity.json": "6755c61771e3f96fe97660899741e7022ab365e2aeed42271b0f02c0fb77a14b",
    "result.json": "3a10c77a8ecba6b3d4678553b1c4c613f210dc235154545c0c351a40f074ac76",
    "ledger.jsonl": "8a8276543be40935a1f962755ff167be3adabea820e162b74ce4c4b5b24f92ce",
}

def sha(data):
    return hashlib.sha256(data).hexdigest()

def registered_inputs(directory):
    data = {}
    for name, expected in REGISTERED.items():
        content = (directory / name).read_bytes()
        if sha(content) != expected:
            raise ValueError(f"registered digest mismatch for {name}")
        data[name] = content
    return data
