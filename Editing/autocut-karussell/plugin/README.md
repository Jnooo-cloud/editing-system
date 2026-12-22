# Autocut Karussell

Turn a video you made with Autocut Kit, a finished video, or an idea you say out loud into Instagram carousels, on your
own board where you retype anything, swap photos, reorder slides and export the PNGs.

## What you need
- **Autocut Kit, set up.** Autocut Karussell runs on top of it: it uses Autocut Kit's tools, your Autocut Kit style (colours,
  fonts, handle) and your past Autocut Kit videos for photos. Autocut Kit itself is never changed.
- **Claude Code** (the Code tab in the Claude desktop app, or a terminal), or **ChatGPT Work** in the ChatGPT desktop
  app. Cowork isn't supported yet.

## Install in Claude Code
Download `autocut-karussell-plugin.zip`, open the Code tab in the Claude desktop app and paste this:

```text
Install Autocut Karussell for me, doing every step yourself and telling me in plain words what's happening:
1. Unzip autocut-karussell-plugin.zip (it's in my Downloads) into ~/autocut-karussell/plugin, replacing anything
   already there. The folder must stay there after installing.
2. Run: claude plugin marketplace add ~/autocut-karussell/plugin
   If it says the marketplace already exists, run: claude plugin marketplace update autocut-karussell
3. Run: claude plugin install autocut-karussell@autocut-karussell -y
   If it's already installed, run: claude plugin update autocut-karussell@autocut-karussell
   If the claude command isn't found, use the one inside the Claude app: the newest
   ~/Library/Application Support/Claude/claude-code/*/*/claude.app/Contents/MacOS/claude
4. Tell me to start a new chat so /autocut-karussell shows up.
```

Updates: download the new zip and paste the same message.

## Install in ChatGPT
1. Download `autocut-karussell.zip`.
2. In the ChatGPT desktop app: your profile icon > Skills, then upload the zip. ChatGPT may mark it "Needs review"
   because it contains code; that's expected.
3. Start a Work task in the same folder you use for Autocut Kit, so it finds your Autocut Kit videos and style, and give the
   task Full access (the same as for Autocut Kit's renders).
4. Ask: "@autocut-karussell make a carousel from my last Autocut Kit video."

Updates: upload the new `autocut-karussell.zip` in place of the old skill.

## Use it
Start a new chat and type `/autocut-karussell` (Claude Code lists it as `/autocut-karussell:autocut-karussell`; in ChatGPT it's
`@autocut-karussell`). Three ways in:

1. **Right after a Autocut Kit edit**, in the same chat: "now carousel this".
2. **A finished video**: drop it into a new chat with `/autocut-karussell`. If it was made with Autocut Kit, the photos come
   from the raw take automatically. If not, it asks for the original recording.
3. **An idea**: `/autocut-karussell` and talk it through. Photos come from one of your past Autocut Kit takes on a similar
   topic, or the slides are designed without photos.

The first time, it asks how many versions you want (1 to 3) and remembers it.

You get a board: one link that holds every carousel you make, newest first. Click any text to retype it, click a
slide for photo, layout and style, Export saves the PNGs in posting order. Five layouts: photo, solid, screenshot,
an iPhone note and a post card (your name, handle and the headshot from your Autocut Kit style). Then say **learn from my edits** in the chat
and your changes carry into the next ones.

Seen a slide you love? `/autocut-karussell:add-layout` with a screenshot of it (in ChatGPT: "@autocut-karussell add this slide as
a layout"). It's rebuilt in your fonts and colours, you look at it next to the original, and a keeper becomes a
layout on your board. Your layouts live in your `autocut-karussell` folder, so updates never touch them.

Words come from your finished video (so cut lines never come back). Photos come from the raw footage between your
words (so no captions or effects are baked in). Any number on a slide is marked for you to confirm, and any line
the kit wrote that you didn't say is flagged.

## Where things live
`~/autocut-karussell/` (in ChatGPT: a `autocut-karussell` folder next to your `autocut-kit` folder): your board, its photos, your
saved edits and the rules learned from them. In Claude Code the `plugin` folder in there is the install itself: to
start over, delete everything in `autocut-karussell` except `plugin`.
