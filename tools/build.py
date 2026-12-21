"""Builds the catalogue Cocoon downloads.

    python3 tools/build.py --out dist [--previous published]

Writes android.json, manifest.json and Amber's save rules to --out. --previous is a folder holding
the published manifest.json: the version goes up by one whenever android.json changes, and a save
rules file's revision whenever that file changes.
"""

import argparse
import hashlib
import json
import os

import save_rules
from platforms import ROOT, build, load


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True)
    parser.add_argument("--previous")
    args = parser.parse_args()

    retroarch, docs = load()
    data = json.dumps(build(retroarch, docs), ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    digest = hashlib.sha256(data).hexdigest()

    version = 1
    old = {}
    published = os.path.join(args.previous, "manifest.json") if args.previous else None
    if published and os.path.exists(published):
        old = json.load(open(published))
        version = old["version"] if old.get("sha256") == digest else old["version"] + 1

    os.makedirs(args.out, exist_ok=True)
    with open(os.path.join(args.out, "android.json"), "wb") as f:
        f.write(data)
    manifest = {"format": 1, "version": version, "file": "android.json", "size": len(data), "sha256": digest}

    rules = []
    for path in save_rules.FILES:
        rules_data, doc = save_rules.read(os.path.join(ROOT, path))
        rules_format = save_rules.file_format(doc)
        if rules_format is None:
            raise SystemExit(f"{path}: no format number")
        rules_digest = hashlib.sha256(rules_data).hexdigest()
        revision = 1
        for entry in old.get("amber", {}).get("save_rules", []):
            if entry["format"] == rules_format:
                revision = entry["revision"] if entry["sha256"] == rules_digest else entry["revision"] + 1
        os.makedirs(os.path.dirname(os.path.join(args.out, path)), exist_ok=True)
        with open(os.path.join(args.out, path), "wb") as f:
            f.write(rules_data)
        rules.append({"format": rules_format, "revision": revision, "file": path, "size": len(rules_data),
                      "sha256": rules_digest})
        print(f"{path} format {rules_format} revision {revision}, {len(rules_data)} bytes, sha256 {rules_digest}")
    manifest["amber"] = {"save_rules": rules}

    with open(os.path.join(args.out, "manifest.json"), "w") as f:
        json.dump(manifest, f, indent=2)
        f.write("\n")
    print(f"android.json version {version}, {len(data)} bytes, sha256 {digest}")


if __name__ == "__main__":
    main()
