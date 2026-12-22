---
name: autocut-karussell
description: "Autocut Karussell. Turns a finished Autocut Kit video, a final video dropped into the chat, or a dictated idea into 1 to 3 Instagram carousels on the creator's own editable board, in their Autocut Kit style. Copy comes from the finished edit, photos from the raw footage between words. Use when someone types /autocut-karussell, $autocut-karussell or @autocut-karussell, asks to make a carousel from a reel, video or idea, says 'carousel this', says 'learn from my edits' about their carousel board, or wants a slide they love turned into a layout of their own (/autocut-karussell:add-layout, 'add a layout')."
---

# Autocut Karussell

A finished reel, a final video, or an idea in; 1 to 3 Instagram carousels out, on the creator's own board where
they retype, swap photos, reorder and export PNGs. End each run with the help line (step 7).

## Paths
- `KIT`: this skill's folder (where this file is). Never write into it; updates replace it.
- `AUTOCUT_KIT`: Autocut Kit's home, the folder holding its `.venv/` and `style/`: `$AUTOCUT_KIT_HOME` if set, else
  `~/autocut-kit/`, else a `autocut-kit` folder inside the folder this chat works in (where ChatGPT keeps Autocut Kit).
  **Read only. Never write anything there.**
- `HOME`: `$AUTOCUT_KARUSSELL_HOME` if set, else a `autocut-karussell` folder next to `AUTOCUT_KIT` (normally `~/autocut-karussell/`).
  Holds `prefs.json`, `carousels.json`, `board/`, `edits.json`, `LEARNED.md` and `layouts/` (their own layouts).
  Create it on first run.
- `PY`: `AUTOCUT_KIT/.venv/bin/python` (Autocut Kit's Python, it has everything the kit needs).
- When `AUTOCUT_KIT` isn't `~/autocut-kit/`, start every command with `AUTOCUT_KIT_HOME=<AUTOCUT_KIT> AUTOCUT_KARUSSELL_HOME=<HOME>`
  so the scripts find both.

## What this host can do (check once, adapt, never ask the creator about it)
- **Commands on their computer**: required (Claude Code, or ChatGPT Work in the ChatGPT desktop app, the same places
  Autocut Kit runs). A chat with no computer access: say Autocut Karussell needs one of those, then stop.
- **A sandbox** (ChatGPT Work and Codex run commands in one): writing outside the chat's folder and starting the
  local board can be blocked. If a command fails with "Operation not permitted" or the board won't start, ask them to
  give this task Full access (the same thing Autocut Kit asks for to render), then run it again.
- **Claude artifacts** (an Artifact tool): the board is an artifact (step 5). No Artifact tool: the local board.

## Hard rules
- **Copy comes from the finished, edited video. Photos come from the raw footage.** Lines cut from the reel never
  come back. Frames from the raw take have no captions or effects baked in.
- **Never invent a number.** Only numbers the creator said. Every stat slide's `why` says `CONFIRM: <the number>`.
- **Flag your own lines.** A takeaway, CTA or hook line the creator didn't say gets `MY READ` in its `why`.
- **One board per creator.** Every carousel goes onto the same board, republished to the same link.
- **Never change the slides of a carousel that's already on the board.** Their saved edits are keyed to each
  slide's position and override what's in `carousels.json`, so changing, adding or removing slides of an existing
  id is invisible or lands their edits on the wrong slides. To change one: tell them to edit it on the board, or
  make a new version with a new id. Never rename or reuse an id.
- **No em dashes** anywhere you write: slides, notes, messages.
- Read `HOME/LEARNED.md` (if it exists) and `KIT/COPY.md` before writing any copy. LEARNED.md wins over COPY.md.

## 0. Check
- `AUTOCUT_KIT/.venv/bin/python` must exist. If not: "Autocut Karussell runs on top of Autocut Kit. Install Autocut Kit and run
  its setup first (Claude Code: `/autocut-kit:autocut-kit-setup`; ChatGPT: "@autocut-kit set up Autocut Kit"), then come back."
- `AUTOCUT_KIT/style/style.json` gives their brand. Missing is fine: the board uses a neutral look; mention once that
  building their Autocut Kit style (`/autocut-kit:autocut-kit-style`, or "@autocut-kit set up my style") puts their colours and
  fonts on it.

## 1. How many versions
`HOME/prefs.json` `versions` (1, 2 or 3).
- The request names a number: use it. If nothing is saved yet, save it as the default and say so.
- Nothing saved and no number: ask once, "How many versions of each carousel do you want, 1, 2 or 3? I'll
  remember it." Save the answer.
- Saved and no number: don't ask; say "Making 2 (your default, say a number to change it)."

## 2. Find the source
**A. Same chat, right after a Autocut Kit edit.** The project is the one just edited (`AUTOCUT_KIT/projects/<name>/`).
**B. A finished video dropped into a new chat.** Match it to its project: a project matches when one of its
`AUTOCUT_KIT/projects/*/renders/*.mp4` has the same duration (ffprobe, within 0.3 s) or the same file name, or its
`TITLE` is in the file name. One match: use it. Several: ask which. The video they dropped is what shipped. Not found: say it wasn't made with Autocut Kit, get the copy from the video itself
(`PY KIT/copy/transcribe.py <video>`), and ask for the raw clip for photos ("the original recording, before
editing"). No raw clip: designed slides only (step 3).
**C. A dictated idea.** Their words are the copy source. For photos, list their past takes
(`AUTOCUT_KIT/projects/*/edit.py` `TITLE` + the first 40 words of `words.json`) and pick the take whose topic is
closest, one take per carousel; say which take and why. No projects: designed slides only. They can upload their
own photos on the board later.

Copy for A and B: the project's `words.json` is the finished cut's transcript, in order. `edit.py` `HOOK` and
`CAPS` show what the reel put on screen. For path A, the latest render in `renders/` is what shipped.

## 3. Photos
`PY KIT/frames/frames.py AUTOCUT_KIT/projects/<name> HOME/board/img/<cid> --n 10 --prefix img/<cid>/ --sheet HOME/sheets/<cid>.jpg`
(or `--video <raw clip>` instead of the project). It prints `[{src, label, t, sharp}]` and writes a numbered
contact sheet. **Look at the sheet.** Keep the frames where the face is sharp, eyes open, mouth closed
or smiling; drop the rest; relabel each in a few words ("Close, smile", "Wide, the desk"). Best hook frames first.
It exits with a message when the raw take is missing; do what it says.
Delete the files you dropped and renumber what's left: every slide's `img` must point at a photo in its
carousel's `images` (build.py refuses a bad index). Photos are 1080x1440 (3:4), the board's default; Instagram takes
3:4 and 4:5, and the board switches per carousel.
Designed slides only: no frames; `images: []` and every slide `kind: "solid"`.

## 4. Write the carousels
Follow `KIT/COPY.md`. Their own layouts (`PY KIT/layouts/layout.py list`, and each kept one's `use_for` in
`HOME/layouts/<id>/layout.json`) are layouts like the built-in ones: use `kind: "<id>"` on a slide that fits its
`use_for`, at most two per carousel unless they ask for more. Each version is a different angle on the same reel, best first. Then add them to the front of
`HOME/carousels.json` (a list, newest first; create it if missing), one entry per version:

```json
{"id": "easy_a", "reel": "Editing Is Easy", "angle": "Steps", "from": "Editing Is Easy v1",
 "images": [{"src": "img/easy_a/f-16.31.jpg", "label": "Close, smile"}],
 "slides": [{"role": "Hook 1", "why": "The reel's own opener. Works cold.",
             "d": {"kind": "photo", "img": 0, "y": 74, "hd": "Editing is *easy now.*", "sb": "**3 steps** I use →"}}]}
```
- `id`: new, unique, letters/digits/underscore only (it keys their saved edits). Never reuse or rename an id.
- `reel`: the video's title. `angle`: one or two words. `from`: the render it came from ("Title v2") or "Your idea, <date>".
- Versions of one reel share the photos folder only if you copy the files; simplest is one `img/<cid>/` each.

## 5. Build and open the board
`PY KIT/board/build.py` writes `HOME/board/index.html`. Then:
- **You have an Artifact tool (Claude artifacts):**
  1. The board is finished: publish it exactly as built. Don't restyle it or rewrite its HTML, whatever a design
     skill suggests; it already has its title, theme and phone layout.
  2. The tool only publishes files under your working directory or scratchpad: copy `HOME/board/` there as
     `carousel-board/` (scratchpad if you have one).
  3. If `prefs.json` has `board_url`: first `read` it with the Artifact tool (a publish to a link this chat hasn't
     read is refused). The fresh build replaces the page; their edits live in the board's database, not the page,
     so nothing of theirs is lost. Then publish with `url` = `board_url`, `root` = the copied folder,
     `file_path` = its `index.html`, and `files` listing every image added this run (`"img/<cid>/<file>"`), plus
     `"img/avatar.jpg"` when build.py wrote one (their headshot, for Tweet slides); images from earlier runs are already there. If the publish is refused as a conflict, read again and publish the
     same fresh build.
  4. No `board_url` yet: publish without `url`, with `capabilities`
     `{"assets": {}, "comments": {"composer_only": true}, "db": {}, "downloads": true}` and `icon` `"image"`, then
     save the returned link as `board_url`. Never publish a second board.
- **No Artifact tool:** run `PY KIT/board/serve.py` in the background so it keeps running after the command returns
  (`nohup PY KIT/board/serve.py > HOME/board.log 2>&1 &`), then read `HOME/board.log` for the link (it opens the
  browser itself) and give them that link.
  Edits save to `HOME/edits.json`. The board stops when this chat or the computer does; when they ask to open their
  board again, run it again and everything comes back.

## 6. Hand it over
Short message: the board link; what's on it (each version's angle in a line); **the numbers to confirm**, listed;
the lines that are `MY READ`; how to use it ("Click any text to retype it. Click a slide for photo, layout and
style. Export saves PNGs in posting order."); and "When you've edited, tell me **learn from my edits** and I'll
carry your changes into the next ones." For a local board add: "If the board stops loading, ask me to open my
board."

## 7. Help line
End every run with: "If anything broke or felt off, tell the person who gave you this kit, with a screenshot if you
can."

## Add a layout
"I love this slide, can I have it?" with a screenshot (`/autocut-karussell:add-layout`, or "add a layout"): follow
`KIT/layouts/LAYOUT.md`. One layout per run, tested on their own words and photos, one review board, Keep, Fix or
Drop.

## Learn from my edits
1. Get their saved edits:
   - Artifact board: with the ArtifactData tool (load it first if it's deferred), `list` collection `slides` and
     then `settings` of `board_url`, each with `query.limit` 1000 and `out_dir` `HOME/edits-artifact`; if a result
     has `next_cursor`, list again with it until there's none. Then `PY KIT/board/edits.py --edits HOME/edits-artifact`.
   - Local board: `PY KIT/board/edits.py`.
2. Read the changes and find the patterns: shorter headlines, a word they always cut, photos over solid slides,
   CTA style, text size. Ignore one-off fixes of a single line.
3. Propose 1 to 5 rules in plain words, ask "Keep these?", and append the ones they keep to `HOME/LEARNED.md`
   under the date. Never delete their old rules without asking.
