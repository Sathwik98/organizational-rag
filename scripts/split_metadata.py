"""One-time script: split consolidated metadata JSON into individual files."""

import json
from pathlib import Path

METADATA_DIR = Path("knowledge_base/metadata")
INPUT_FILE = METADATA_DIR / "documents_metadata.json"

data = json.loads(INPUT_FILE.read_text())

for entry in data:
    doc_id = entry["document_id"]
    out_path = METADATA_DIR / f"{doc_id}.json"
    out_path.write_text(json.dumps(entry, indent=2))
    print(f"  ✅ {out_path.name}")

print(f"\nDone — {len(data)} files written to {METADATA_DIR.resolve()}")
