---
description: Make a new effect from any video: a link or a file, and when the effect plays
argument-hint: [link or file] [seconds, like 17-19, or describe the moment]
---
Use the autocut-kit skill's new-effect steps (`effect/EFFECT.md` in the skill) to rebuild the effect as the creator's own
and add it to their library.

What they sent: $ARGUMENTS

- Nothing after the command: ask for the video and when the effect plays, in one line (they can drag the file into
  this window). To see the effects they already have: `/autocut-kit:effect-list`.
- A video but no moment, or a moment but no video: ask for the missing one in one line.
- If setup hasn't printed READY on this computer, or there's no style yet, do that first (SKILL.md step 0).
