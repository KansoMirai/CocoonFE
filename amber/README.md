# Amber save rules

`save_rules.yaml` tells Amber, Cocoon's RomM pod, where each Android emulator keeps its saves and how to find them, so that Cocoon can sync them with RomM. Adding or fixing an emulator is a change to this file. How saves are packed is Sigil's job; this file only names Sigil's layout for each emulator.

## How a change reaches players

1. Run `python3 tools/check.py` and fix what it reports. The same check runs on every pull request.
2. Merge the change to main.
3. The Publish platforms workflow publishes the file to the `catalogue` branch the next time it runs, once a day. Run the workflow by hand to publish it straight away. Each published change raises the file's `revision` in `manifest.json`.
4. Cocoon looks for a new catalogue a few times a day and uses the new rules from then on.

Cocoon reads the whole file or none of it: one entry it cannot read means the file is not used. The check catches the usual mistakes but not all of them.

A new field, or a new value for a field such as `find:`, needs a Cocoon version that knows it. Released versions refuse a file with an emulator field or value they do not know, so add one only once that version is out.

## Writing values

Every value is read as text: `checked: true`, `settle: 3` and `value: "no"` are the words `true`, `3` and `no`. Quote paths, since a value that starts with `{` is otherwise read as a mapping. `""` is an empty value. Anchors and aliases are not allowed, and neither is a key written twice.

## Top level

- `format`: `1`. Cocoon reads only the format it was built for.
- `folders`: names for folders used in paths. `data` is `{volume}/Android/data/{app}/files`, the launched app's own folder.
- `platforms`: Cocoon's platform id (the name of its file in `android/`) and the name Sigil knows the platform by. A platform that is not listed has no save sync.
- `emulators`: one entry per emulator. The key is the entry's id, used by `like:`.

## Paths

- `{volume}` is each storage volume in turn, internal storage first.
- `{app}` is the package that was launched.
- `{data}`, or any other name from `folders:`, is written out from `folders:`.
- `{root}` is the save folder that was found. It may only start the path of a `settings:` or `profile:` file.

Every other path must start at `{volume}` once the names from `folders:` are written out, so `{data}/saves` is fine. No path may contain a `..` segment. `has:`, `keeps:` and `heartbeat:` are relative to the save root and do not start with `/`; `keeps:` and `heartbeat:` take no placeholders.

## Emulator fields

- `name`: shown to the player. Required.
- `apps`: the Android packages the entry covers. Required. A package can be listed under one emulator only.
- `like`: the id of another entry to copy first. Fields written in this entry replace the copied ones. `name`, `apps` and `checked` are never copied.
- `layout`: Sigil's name for how the emulator stores saves. Either one name, or one per platform (`{ gc: dolphin_standalone, wii: dolphin_standalone }`), which also limits the entry to those platforms. `core` means the RetroArch core that runs the game decides, and needs `cores:`.
- `find`: how the save folder is found.
  - `folders` (the default): the first of `roots:` that is there.
  - `retroarch`: read `retroarch.cfg` (the one the launch names, then those in `config:`), then fall back to `roots:`. Goes with `layout: core`.
  - `beside_rom`: the folder the game file is in, unless one of `roots:` already holds this game's save.
- `config`: where `retroarch.cfg` may be, in the order to try.
- `roots`: folders to look in, best first. Each is a path, or `{ at: path, has: [names] }`. `has:` lists something only the emulator itself leaves there once it has run. Never use the saves folder for it, since a first pull makes that folder too, and do not rely on the folder merely being there: Android makes an empty `Android/data` folder for every app. Without `has:`, being there is enough. `find: folders` and `find: retroarch` need at least one root.
- `fresh`: what a first pull may do when the emulator has not been opened on this device. `create` writes to the first root on internal storage, so put first the folder the emulator uses when left as it comes. `wait` (the default) does nothing until the emulator has made its own folder; use it only when saves cannot be placed before the emulator has run.
- `pick`: which root wins when more than one is in use. `first` (the default), or `newest`, the root whose `has:` file changed last. `newest` needs `has:` on every root.
- `mirror`: `true` for a `beside_rom` emulator that reads the save from beside the game on one device and from the first of `roots:` on another, with no setting Amber can read to tell which. Amber then keeps both copies the same. Needs `find: beside_rom` and at least one root.
- `claim`: `session`, for an emulator that can keep every game's saves on one shared memory card whose saves carry no game id (Dreamcast, Saturn, Sega CD). A new save on the card belongs to the game whose session wrote it.
- `settle`: seconds, from 1 to 30, for an emulator that writes its save piece by piece and pauses the game when the player leaves it (Flycast). A save written less than that long before the player left is held back until a later return to Cocoon or the end of the session.
- `heartbeat`: files under the save root that the emulator rewrites in every session (PPSSPP rewrites `PSP/SYSTEM/.nomedia` at every game start). After a session that wrote none of them, the sync log says the emulator did not use the folder Amber found. Syncing carries on as before.
- `cores`: RetroArch only.
  - `same`: builds of one core that Sigil knows under a single name.
  - `srm`: cores that keep a game's save as `<game file name>.srm` and nothing else. A core Sigil has its own layout for needs no line; a core in neither place is not synced.
  - `off`: cores not synced under RetroArch.
  - `folders`: the folder RetroArch sorts a core's saves into when "Sort saves into folders by core name" is on, which is the core's own name for itself.
- `settings`: the emulator's settings file, or a list of them tried in order. Each has `file:` (an ini file) or `json:` (a file holding one JSON object), and some of:
  - `options`: settings handed to Sigil, such as which memory card a slot uses.
  - `must`: values that must hold for the saves to be where the rules say. Any other value means the saves were moved and the game is not synced.
  - `needs`: the same shape as `must`, for settings Amber cannot sync with. The player is asked to change them.
  - `under`: for `json:`, the object the keys are in (`global`, or `a.b` for one deeper).
  - `folder`: a setting that names the save folder, `{ section:, key:, name: }`, or `{ section:, key:, is: root }` when it names the root itself.
  - `unset`: what an option counts as when the file leaves it out, by app version: `{ up_to: "2.6", value: "no" }`, or a list of them with the oldest first.

  The `aethersx2`, `armsx2`, `duckstation` and `flycast` entries show each of these in use.
- `profile`: `{ file:, section:, key: }`, where the emulator notes its active user profile (the Switch emulators).
- `keeps`: files of the emulator's own beside its saves that a pull never removes when the save coming in has none of them. Patterns from the save root: `*` is any part of one name, `**` any number of folders.
- `checked`: see below.

## checked

Set `checked: true` only once someone has watched the emulator load a save Amber wrote, on a real device. Entries without it sync only for players who turn on "Sync unchecked emulators". Put the device, the emulator's version and the date in the commit message.
