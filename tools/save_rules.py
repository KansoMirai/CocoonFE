"""Amber's save rules, amber/save_rules.yaml: where each emulator keeps its saves.

Cocoon reads the file as text only (3 is "3", true is "true"), so it is loaded the same way here.
These checks catch the usual editing mistakes; Cocoon's own reader has the final say.
"""

import json
import os
import re
import subprocess

from platforms import ROOT, TOOLS

# The rules files published with the catalogue, one per format, relative to the repository root.
FILES = ["amber/save_rules.yaml"]

FORMAT = 1
MAX_CHARS = 256 * 1024
MAX_SETTLE_SECONDS = 30
MAX_LIKE_DEPTH = 8

TOP_KEYS = {"format", "folders", "platforms", "emulators"}
ENTRY_KEYS = {"name", "apps", "like", "layout", "find", "config", "roots", "fresh", "checked", "cores", "pick",
              "settings", "profile", "keeps", "mirror", "claim", "settle", "heartbeat"}
CORE_KEYS = {"same", "srm", "folders", "off"}
SETTINGS_KEYS = {"file", "json", "options", "must", "needs", "under", "folder", "unset"}
PROFILE_KEYS = {"file", "section", "key"}
CHOICES = {
    "find": {"folders", "retroarch", "beside_rom"},
    "fresh": {"create", "wait"},
    "pick": {"first", "newest"},
    "checked": {"true", "false"},
    "mirror": {"true", "false"},
    "claim": {"session"},
}
PLACEHOLDER = re.compile(r"\{([^}]*)\}")
RUNTIME_PLACEHOLDERS = {"volume", "app"}


def read(path):
    """The file's bytes and what it holds, every value as text. Raises ValueError when it isn't YAML."""
    with open(path, "rb") as f:
        data = f.read()
    result = subprocess.run(["ruby", os.path.join(TOOLS, "yaml_to_json.rb"), "--text", path],
                            capture_output=True, text=True)
    name = os.path.basename(path)[:-len(".yaml")]
    if result.returncode:
        raise ValueError(result.stderr.strip().removeprefix(f"{name}: "))
    return data, json.loads(result.stdout)[name]


def file_format(doc):
    value = doc.get("format") if isinstance(doc, dict) else None
    return int(value) if isinstance(value, str) and value.isdigit() else None


def texts(value):
    """A name or a list of names, as Cocoon takes them. None when it is neither."""
    if value is None:
        return []
    if isinstance(value, str):
        return [value]
    if isinstance(value, list) and all(isinstance(v, str) for v in value):
        return value
    return None


def problems(path):
    name = os.path.relpath(path, ROOT)
    try:
        data, doc = read(path)
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return [f"{name}: isn't UTF-8 text"]
    except ValueError as error:
        return [f"{name}: {error}"]
    found = []
    # Cocoon counts UTF-16 characters.
    if len(text.encode("utf-16-le")) // 2 > MAX_CHARS:
        found.append(f"{name}: is over {MAX_CHARS} characters, more than Cocoon reads")
    if not isinstance(doc, dict):
        return found + [f"{name}: needs format:, platforms: and emulators:"]
    for key in doc:
        if key not in TOP_KEYS:
            found.append(f"{name}: unknown field {key}")
    if doc.get("format") != str(FORMAT):
        found.append(f"{name}: format is {doc.get('format')}, this check knows format {FORMAT}")
        return found

    def mapping(key):
        value = doc.get(key)
        if value is None:
            return {}
        if not isinstance(value, dict):
            found.append(f"{name} > {key}: expected a mapping")
            return {}
        return value

    folders = mapping("folders")
    for key, value in folders.items():
        if not isinstance(value, str):
            found.append(f"{name} > folders > {key}: expected a folder")
    folders = {k: v for k, v in folders.items() if isinstance(v, str)}

    platforms = mapping("platforms")
    if not platforms:
        found.append(f"{name}: lists no platforms")
    for key, value in platforms.items():
        if not isinstance(value, str) or not value.strip():
            found.append(f"{name} > platforms > {key}: needs Sigil's name for the platform")

    raw = mapping("emulators")
    if not raw:
        found.append(f"{name}: lists no emulators")
    owner = {}
    for eid, own in raw.items():
        where = f"{name} > emulators > {eid}"
        if not eid.strip():
            found.append(f"{name} > emulators: an entry has no id")
            continue
        if not isinstance(own, dict):
            found.append(f"{where}: expected a mapping")
            continue
        for key in own:
            if key not in ENTRY_KEYS:
                found.append(f"{where}: unknown field {key}")
        entry = resolve(eid, raw, found, where)
        if entry is None:
            continue
        check_entry(where, entry, folders, platforms, found)
        for app in texts(entry.get("apps")) or []:
            if app in owner:
                found.append(f"{where}: {app} is already listed under {owner[app]}")
            owner.setdefault(app, eid)
    return found


def resolve(eid, raw, found, where):
    """The entry with what it copies through like: underneath its own fields, as Cocoon builds it."""
    chain, entry = [eid], raw[eid]
    while isinstance(entry, dict) and entry.get("like"):
        parent = entry["like"]
        if parent == eid or parent in chain:
            found.append(f"{where}: like: goes round in a circle through {parent}")
            return None
        if parent not in raw or not isinstance(raw[parent], dict):
            found.append(f"{where}: like: {parent} names no entry")
            return None
        if len(chain) > MAX_LIKE_DEPTH:
            found.append(f"{where}: its like: chain is longer than {MAX_LIKE_DEPTH}")
            return None
        chain.append(parent)
        entry = raw[parent]
    merged = {}
    for i, link in enumerate(reversed(chain)):
        if i:
            # What makes an entry itself is never copied.
            for key in ("name", "apps", "checked"):
                merged.pop(key, None)
        merged.update({k: v for k, v in raw[link].items() if k != "like"})
    return merged


def expand(pattern, folders):
    """A folder with the names from folders: written out. Raises ValueError when it can't be one."""
    out = pattern
    for _ in range(4):
        for placeholder in PLACEHOLDER.findall(out):
            if placeholder not in RUNTIME_PLACEHOLDERS and placeholder not in folders:
                raise ValueError(f"{{{placeholder}}} is not {{volume}}, {{app}} or a name from folders:")
        out = PLACEHOLDER.sub(lambda m: m.group(0) if m.group(1) in RUNTIME_PLACEHOLDERS else folders[m.group(1)],
                              out)
    if not out.startswith("{volume}"):
        raise ValueError(f"\"{pattern}\" must start at {{volume}} or a name from folders:")
    if ".." in out.split("/"):
        raise ValueError(f"\"{pattern}\" must not climb with ..")
    return out


def settings_file(pattern, folders):
    if not pattern.startswith("{root}"):
        return expand(pattern, folders)
    rest = pattern[len("{root}"):]
    if not rest.startswith("/") or ".." in rest.split("/") or "{" in rest:
        raise ValueError(f"\"{pattern}\" must be a file under {{root}}")
    return pattern


def inside(path):
    """A path that stays inside the save root."""
    return path.strip() and not path.startswith("/") and all(part not in ("..", "") for part in path.split("/"))


def check_entry(where, entry, folders, platforms, found):
    def path(value, kind="folder"):
        try:
            (settings_file if kind == "file" else expand)(value, folders)
        except ValueError as error:
            found.append(f"{where}: {error}")

    if not isinstance(entry.get("name"), str) or not entry["name"].strip():
        found.append(f"{where}: needs a name")
    apps = texts(entry.get("apps"))
    if apps is None:
        found.append(f"{where}: apps is a list of Android packages")
    elif not apps:
        found.append(f"{where}: needs at least one app")

    for key, allowed in CHOICES.items():
        if key in entry and entry[key] not in allowed:
            found.append(f"{where}: {key}: {entry[key]} is not {' or '.join(sorted(allowed))}")
    if "settle" in entry:
        settle = entry["settle"]
        if not (isinstance(settle, str) and settle.isdigit() and 1 <= int(settle) <= MAX_SETTLE_SECONDS):
            found.append(f"{where}: settle: {settle} is not a number of seconds from 1 to {MAX_SETTLE_SECONDS}")

    layout = entry.get("layout")
    if layout is None:
        found.append(f"{where}: needs a layout")
    elif isinstance(layout, dict):
        if not layout:
            found.append(f"{where}: layout lists no platform")
        for platform, value in layout.items():
            if platform not in platforms:
                found.append(f"{where}: layout names platform {platform}, which platforms: does not list")
            if not isinstance(value, str) or not value.strip():
                found.append(f"{where}: layout > {platform}: needs Sigil's layout name")
    elif not isinstance(layout, str) or not layout.strip():
        found.append(f"{where}: layout is one name, or a name per platform")

    roots = entry.get("roots")
    if roots is not None and not isinstance(roots, list):
        found.append(f"{where}: roots is a list of folders")
        roots = []
    roots = roots or []
    for root in roots:
        if isinstance(root, str):
            path(root)
        elif isinstance(root, dict):
            for key in root:
                if key not in ("at", "has"):
                    found.append(f"{where}: a root says at: and has:, not {key}")
            if not isinstance(root.get("at"), str):
                found.append(f"{where}: a root needs at:")
            else:
                path(root["at"])
            has = texts(root.get("has"))
            if has is None:
                found.append(f"{where}: has: is a name or a list of names")
            for marker in has or []:
                if not inside(marker):
                    found.append(f"{where}: has: \"{marker}\" must be a path inside the root")
        else:
            found.append(f"{where}: a root is a folder, or {{ at:, has: }}")

    configs = texts(entry.get("config"))
    if configs is None:
        found.append(f"{where}: config is a list of files")
    for config in configs or []:
        path(config)

    settings = entry.get("settings")
    for source in settings if isinstance(settings, list) else [settings] if settings is not None else []:
        if not isinstance(source, dict):
            found.append(f"{where}: each of settings is a file: or json: entry")
            continue
        for key in source:
            if key not in SETTINGS_KEYS:
                found.append(f"{where}: settings: unknown field {key}")
        files = [source[k] for k in ("file", "json") if k in source]
        if len(files) != 1 or not isinstance(files[0], str):
            found.append(f"{where}: settings needs file: or json:, one of them")
        else:
            path(files[0], "file")
    if isinstance(settings, list) and not settings:
        found.append(f"{where}: settings lists no file")

    profile = entry.get("profile")
    if profile is not None:
        if not isinstance(profile, dict):
            found.append(f"{where}: profile says file:, section: and key:")
        else:
            for key in profile:
                if key not in PROFILE_KEYS:
                    found.append(f"{where}: profile says file:, section: and key:, not {key}")
            if not isinstance(profile.get("file"), str):
                found.append(f"{where}: profile needs file:")
            else:
                path(profile["file"], "file")
            if not isinstance(profile.get("key"), str) or not profile["key"].strip():
                found.append(f"{where}: profile needs key:")

    cores = entry.get("cores")
    if cores is not None:
        if not isinstance(cores, dict):
            found.append(f"{where}: cores says same:, srm:, folders: and off:")
        else:
            for key in cores:
                if key not in CORE_KEYS:
                    found.append(f"{where}: cores says same:, srm:, folders: and off:, not {key}")

    for key, files_only in (("keeps", False), ("heartbeat", True)):
        values = texts(entry.get(key))
        if values is None:
            found.append(f"{where}: {key} is a list of names")
        for value in values or []:
            if not inside(value) or "{" in value or (files_only and "*" in value):
                found.append(f"{where}: {key}: \"{value}\" must be inside the save root")

    find = entry.get("find", "folders")
    if find in ("folders", "retroarch") and not roots:
        found.append(f"{where}: find: {find} needs roots:")
    if find == "retroarch" and layout != "core":
        found.append(f"{where}: find: retroarch goes with layout: core")
    if layout == "core" and cores is None:
        found.append(f"{where}: layout: core needs cores:")
    if entry.get("mirror") == "true" and (find != "beside_rom" or not roots):
        found.append(f"{where}: mirror: true goes with find: beside_rom and at least one root")
    if entry.get("pick") == "newest" and any(not isinstance(r, dict) or not r.get("has") for r in roots):
        found.append(f"{where}: pick: newest needs has: on every root")
