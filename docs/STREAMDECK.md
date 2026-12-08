# Stream Deck Plug-in

Void Command ships an Elgato Stream Deck plug-in with two actions, **Keybinds** and
**Sequences**. Players install it from **Settings › Stream Deck**. This page is for working
on it.

## Pieces

| Where | What |
| --- | --- |
| `assets/streamdeck/io.github.existent-0.voidcommand.sdPlugin/` | The plug-in folder, as Stream Deck loads it |
| `  manifest.json` | Elgato manifest: SDK 2, Stream Deck 7.1+, Node.js 24, Windows only |
| `  bin/plugin.js` | The background part. Plain Node.js (Stream Deck brings Node 24, which has `WebSocket` and `fetch`), so there are no packages and no build step |
| `  ui/keybind.html`, `ui/sequence.html`, `ui/panel.js`, `ui/panel.css` | The settings panel under a key, in the Void theme's colors |
| `  imgs/` | Made by `tools/make_streamdeck_images.py`; run it again after changing the theme or icons |
| `dudecmd/streamdeck/plugin.py` | Packs the folder into `Void Command.streamDeckPlugin` (a zip of the folder, with an entry for every folder), stamps the app's version into the manifest, and adds the theme's fonts |
| `dudecmd/streamdeck/link.py` | The local link the plug-in talks to |
| `dudecmd/ui/settings.py` (`_streamdeck`) | Settings › Stream Deck: Install, Show Plug-in File, and the on/off switch |

The plug-in's version is always the app's (`0.13.0` becomes `0.13.0.0`), so a Void Command
update brings a plug-in update, and the Settings page offers **Update Plug-in** while the
installed one is older.

## The link

While **Allow Stream Deck buttons** is on, Void Command runs a small JSON web server on
`127.0.0.1` (a random free port) and writes `%LOCALAPPDATA%\VoidCommand\streamdeck.json`:

```json
{"api": 1, "port": 53254, "token": "<random, new every start>", "pid": 1234, "version": "0.13.0"}
```

The plug-in reads that file and sends `Authorization: Bearer <token>` with every request.
When a request fails it reads the file again, so a restarted Void Command is found on its
own. The file is removed when the link stops (only if it still holds this run's token).

| Request | Answer |
| --- | --- |
| `GET /v1/catalog` | `{keybinds: {items: {id: {name, keys}}, views: {categorized: [{name, ids}], in_game: [...]}}, sequences: {items: {id: {name, on}}, groups: [{name, ids}]}, view, ready, note, rev, app, version, api}` |
| `GET /v1/catalog?rev=R` | `{rev, same: true, ready, note}` when nothing changed |
| `POST /v1/run` `{kind: "keybind" \| "sequence", id}` | `{ok, reason}` |

Turned away with 403: no or wrong token, any `Origin` header (a web page), or a `Host` other
than `127.0.0.1` / `localhost` (DNS rebinding).

Keybinds lists every action with a keyboard or mouse bind, under the same headings as the
Commands page. A button press goes through the same executor as voice
(`VoicePipeline.queue_action` / `queue_sequence`), so the focus check, Abort, overlapping
commands, and the Diagnostics log all apply. Its "heard" text is `(Stream Deck)`. If the
action has a voice command, that command's key choice, hold time, and sticky hold are used.

## The plug-in

- Polls `/v1/catalog?rev=` every 4 s while any key is on screen, and when a panel opens.
- Key title: the item's name, wrapped to about 10 letters by 3 lines, unless **Name on
  key** is off (then the player's own title shows).
- Key picture: `key` (big symbol) without a name, `key-named` (small symbol at the top)
  with one, and the `-off` version of either while Void Command isn't there, isn't ready,
  or the Sequence is turned off. Sent with `setImage` as SVG data URLs.
- A press that can't run shows Stream Deck's alert triangle, and the panel says why.
- Settings saved per key: `{id, name, view, category, showName}`. `name` keeps the key
  labeled while Void Command isn't running.

## Trying it out

1. `python -m pytest tests/test_streamdeck.py`
2. Run Void Command from source, turn on Stream Deck in Settings, and click **Install
   Plug-in**. Stream Deck asks to install it.
3. The plug-in's log is `%APPDATA%\Elgato\StreamDeck\logs\io.github.existent-0.voidcommand0.log`;
   Stream Deck's own is `StreamDeck.log` in the same folder.

If double-clicking the file does nothing (the log shows `openFile` but no `installLocal`),
Stream Deck was started with administrator rights. Quit it from the tray and open it again.

`panel.js` has `window.voidCommandPreview(state, settings)` for looking at the panel in a
plain browser without Stream Deck.
