# Amber save rules

`save_rules.yaml` tells Amber where each emulator keeps its saves. Run `python3 tools/check.py` before opening a pull request. A merged change reaches Cocoon in about a day.

Every value is text. Put paths in quotes.

## Paths

| Written | Means |
|---|---|
| `{volume}` | Each storage volume in turn, internal storage first |
| `{app}` | The package that was launched |
| `{data}` | `{volume}/Android/data/{app}/files` |
| `{root}` | The save folder that was found. Only in a `settings` or `profile` file |

A path starts with `{volume}` or `{data}` and has no `..` in it.

## Fields

| Field | Set it to |
|---|---|
| `name` | The emulator's name as players see it |
| `apps` | Its Android packages. A package can be in one entry only |
| `like` | The id of another entry, to copy its fields. `name`, `apps` and `checked` are not copied |
| `layout` | Sigil's layout for each platform, `{ nds: melonds }`. The entry then covers those platforms only. `core` for RetroArch |
| `find` | `folders`: use the first of `roots` that exists. This is the default. `beside_rom`: use the folder the game is in. `retroarch`: read `retroarch.cfg` |
| `roots` | Folders to look in, best first. A path, or `{ at: path, has: name }` |
| `fresh` | `create`: the first download may make the first root. `wait`: do nothing until the emulator has made its own folder. This is the default |
| `pick` | `first`, the default, or `newest`: of the roots that exist, the one whose `has` file changed last |
| `mirror` | `true` with `find: beside_rom`: keep the save beside the game and the one in the first root the same |
| `claim` | `session`: a new save on a shared memory card belongs to the game that was running |
| `settle` | Seconds, 1 to 30. A save written this soon before the player left is uploaded later |
| `heartbeat` | Files the emulator rewrites in every session |
| `keeps` | Files a download never deletes. `*` is part of a name, `**` is any folders |
| `settings` | The emulator's settings file |
| `profile` | `{ file, section, key }`: where the emulator notes its active user |
| `config` | RetroArch only. Where `retroarch.cfg` may be |
| `cores` | RetroArch only |
| `checked` | `true` once someone has watched the emulator load a save Amber downloaded. Say the device, emulator version and date in the commit |

An entry without `checked: true` syncs only for players who turn on "Sync unchecked emulators".

## Examples

### One folder

```yaml
pizzaboy_ds:
  name: Pizza Boy Double Slice
  apps: [com.pizzaemulators.pbds]
  checked: true
  layout: { nds: melonds }
  roots:
    - "{data}/save"
  fresh: create
```

Pizza Boy keeps each save as `<game>.sav` in `Android/data/com.pizzaemulators.pbds/files/save`, which is `{data}/save`. `melonds` is Sigil's layout for a DS save file. `fresh: create` is safe because the emulator uses that folder without being told to.

### Several possible folders

```yaml
dolphin:
  layout: { gc: dolphin_standalone, wii: dolphin_standalone, wiiware: dolphin_standalone }
  roots:
    - { at: "{data}", has: Config }
    - { at: "{volume}/dolphin-emu", has: Config }
    - { at: "{volume}/mmjr", has: Config }
  fresh: create
```

Dolphin and its forks use different folders. Android makes an empty `Android/data` folder for every app, so a folder being there proves nothing. `has: Config` names a folder Dolphin makes when it runs, and the first root that has it is used. Never name the saves folder in `has`, because a download makes that folder too.

### Saves beside the game

```yaml
melonds:
  layout: { nds: melonds, ndsi: melonds }
  find: beside_rom
  mirror: true
  roots:
    - "{data}/saves"
    - "{volume}/melonDS/saves"
  fresh: create
```

melonDS saves next to the game file, or in its own folder, and no setting Amber can read says which. `mirror: true` keeps both copies the same, so the emulator finds the save either way.

### Copying an entry

```yaml
thread3d:
  like: azahar
  name: Thread3D
  apps: [org.thread3d.app]
  checked: true
  roots:
    - { at: "{volume}/Thread3D", has: [nand, sysdata] }
    - { at: "{data}", has: [nand, sysdata] }
```

Thread3D stores saves the way Azahar does, in other folders. `like: azahar` copies the layout and the rest, and `roots` replaces Azahar's.

### Reading the emulator's settings

```yaml
duckstation:
  layout: { psx: duckstation }
  roots:
    - { at: "{data}", has: settings.ini }
    - { at: "{volume}/duckstation", has: settings.ini }
  pick: newest
  settings:
    file: "{root}/settings.ini"
    options: { MemoryCards: [Card1Type, Card2Type] }
    must:
      MemoryCards:
        Card1Path: [""]
        Card2Path: [""]
    needs:
      MemoryCards:
        Card1Type: [PerGameTitle, PerGame, PerGameFileTitle, Shared]
    folder: { section: MemoryCards, key: Directory, name: memcards }
```

| In `settings` | Set it to |
|---|---|
| `file` or `json` | The ini file, or a file holding one JSON object. A list of settings is tried in order |
| `under` | For `json`: the object the keys are in |
| `options` | Settings handed to Sigil, by section. Here, which kind of card each slot uses |
| `must` | Values a setting has to have. Any other value means the saves were moved, and the game is not synced |
| `needs` | Values a setting has to have for Amber to work. With any other value the player is asked to change it |
| `folder` | A setting that names the save folder. `name` is the folder used when the setting is empty. `is: root` when the setting names the root itself |
| `unset` | What an option counts as when the file leaves it out, by app version: `{ up_to: "2.6", value: "no" }` |

DuckStation can run from two folders, so `pick: newest` takes the one whose `settings.ini` changed last. The card paths must be empty, because a card with its own path is not in the save folder. `Card1Type` has to be a kind with a card to sync.

### RetroArch cores

```yaml
cores:
  same:
    mupen64plus_next_gles3: mupen64plus_next
  srm:
    - mgba
  off:
    - dolphin
  folders:
    mgba: mGBA
```

| In `cores` | Set it to |
|---|---|
| `same` | A build of a core, and the name Sigil knows that core by |
| `srm` | Cores that keep a save as `<game file name>.srm` and nothing else |
| `off` | Cores that are not synced under RetroArch |
| `folders` | The folder RetroArch sorts a core's saves into when it sorts by core name |

A core Sigil has its own layout for needs no line. A core in neither `srm` nor Sigil's list is not synced.

## New fields

A field or value that is not on this page needs a Cocoon release that knows it. Older versions refuse a file that has one.
