# Card brief (every card agent reads this, then the creator's STYLE.md, then its own prompt)

You are building one full-screen motion-graphic card for a 1080x1920, 30fps vertical video. The card hard-cuts in
over the speaker while their voice keeps playing; the main edit lays live captions over it. It must look like it
came from the same hand as every other card in the video, and like the creator, not like this kit.

KIT is this repo. PROJECT is the video's folder (your prompt gives both). When your prompt gives a `PATH=` prefix (the kit's own
ffmpeg and Node), start every shell command with it.
- `PROJECT/style/STYLE.md`: the creator's style in words, with a Hi-fi section that says how their cards should
  feel (read it first). `PROJECT/style/brand.css`: their tokens and fonts.
- `KIT/kit/TOKENS.md`: every token and what it means. `KIT/kit/card.css`: type voices and devices built on them.
- `KIT/cards/LIBRARY.md`: the card patterns, plus the creator's own in `HOME/cards/LIBRARY.md` (on the same name
  theirs wins); start from the closest one when your prompt names it.
- `KIT/kit/template.html`: a working skeleton with `q()`, `tok()`, `draw()` and `count()`.

Start: make your folder `PROJECT/cards/<id>/` and copy into it the library card you start from (if any), then
`PROJECT/style/brand.css`, `PROJECT/style/fonts/`, `KIT/kit/card.css`, `PROJECT/public/vendor/` (GSAP),
`KIT/kit/hyperframes.json`.
Never edit KIT, the style pack, or other cards.

## Style rules (hard)
- Every colour and font is a token. No hex, rgb or font names in your card: CSS uses `var(--...)`, JS reads `tok()`.
- Three voices, never swapped: `.display` speaks (titles, big figures, emphasis), `.text` informs (labels),
  `.mono` measures (every number, unit, axis, year, kicker).
- Grounds: `.ground-light` or `.ground-dark` on `#root`, whichever your prompt names.
- Fixed meaning: accent = emphasis, the thing to look at; negative = losses, down; positive = gains, up; ink or
  light = people and plain facts. Use `--c-accent-light`, `--c-neg-light`, `--c-pos-light` on a light ground.
- Data by rank: `--c-data-1` is the hero (the bar, segment or line to look at), `--c-data-2` and `--c-data-3` the
  rest. They come from the ground on `#root` (the pack makes them tints of the accent or its series colours), so
  read them in JS with `tokOn()`, not `tok()`. Text on an accent fill (a chip, a tag): `--c-on-accent(-light)`.
- Hairlines 1.5-3px, corners `var(--radius)`. Depth comes only from the pack: when its `grounds.card` is set,
  `<div class="panel"></div>` is the first child of `#cam` (brand.css draws it: surface, light edge, shadow) and
  everything to read sits on it; with none it stays hidden, keep it anyway. NO other gradients, glows, blur as
  decoration, drop shadows, glassmorphism, emoji, clip art or decorative icons. Simple hairline diagrams are fine.
- Real artifacts first: screenshots of the source, scans of real objects, what the creator sends. A generated
  image only when your prompt hands you one; never make your own.
- No em dashes in on-screen text; use the real minus "−" for negatives.
- Data to scale: areas, lengths and splits are true to the numbers.

## Layout (hard)
- Without a panel: content in x 70-1010, y 250-1150. y 1170-1430 is the caption band: ground only. Nothing to read
  below y 1470.
- With a panel (the pack's `grounds.card`): content inside it, `--panel-pad` in from its edges, so x 152-928 and
  y 300 to `--panel-y` + `--panel-h` − 64. Outside the panel: ground only. The panel already ends above the pack's
  captions; the debug overlay follows the pack (`--dbg-*` in brand.css), so red means a real problem.
- Library cards were laid out before the panel existed: with a panel, keep the card's idea and re-lay it into the
  panel box rather than squeezing the old layout.
- A whip starts 300px left of its spot, so left-aligned items cross the bare ground for 2 frames. To have them slide
  out from under the panel's edge, put the content in a box over the panel (`--panel-*`) with `overflow:hidden`
  (not clip-path: `check` then skips the clipped elements).
- `--c-data-2/-3` are fills: on a dark ground they are too dark for text. Quieter text uses `--c-muted-dark` or
  `--c-light`; the rank goes on a fill (a chip, a bar) behind it.
- Big serif display figures have a tall line box: `check` may call a label above one overlapping when the letters
  don't touch. Mark the figure `data-layout-allow-overlap` and say why in a comment.
- Phone-readable: key numbers >= 96px, labels >= 30px, footnotes 24px (texture, not essential).

## Motion
- The creator's `STYLE.md` sets the pace (calm, normal or punchy). Within it:
- Hard cut in: frame 0 already shows the ground and the frame of the idea (axes, outlines, kicker). The kicker never
  goes through `enter()`. With the pack's `card_transition` push, the engine slides the card in over its first 0.4s
  and out over its last 0.4s: land the first beat at 0.35s or later and nothing new in the last 0.5s.
- Every key beat lands on its spoken word from your prompt (card seconds, ±0.05s, snapped with `q()`), 2-3 frames
  early so the visual lands as the word does. `enter()` takes the time the move starts; a whip or spring reads about
  0.15s later, so start those about 5 frames before the word.
- Every entrance through `enter(sel, t)`, every bar through `grow(sel, t)`, every number through `count()`, all
  from `KIT/kit/template.html` (copy them into a library card that lacks them). They read the pack's `--move-*`
  tokens: the entry (rise, whip, pop or mask), its curve and duration, and whether numbers roll or snap. Don't
  hand-write entrance tweens; `enter(sel, t, { kind: 'rise' })` when one element must differ. Lines draw with
  stroke-dashoffset (`draw()`). Numbers keep fixed decimals so widths never jitter.
- A status that changes (bereit, läuft, fertig): `leave()` the old one, `enter(sel, t, { kind: 'snap' })` the new one.
- Highlight a word or a code line with `mark(sel, t)`: the captions' marker (bar wipes in, the text under it turns
  white), `rank` 2-3 for the lesser ones. Never a hand-written colour tween: it leaves muted text on the fill.
- A live readout (a render counter, a clock) runs from one clock tween's onUpdate, and a bar tied to it runs from
  the same clock (or `grow(sel, t, dur, null, 'none')`), so it never races ahead or overshoots. Compare the clock with a 1e-3
  tolerance at exact frames, or the last frame can read 299 instead of 300.
- One slow camera push across the card (`#cam` 1 to 1.02-1.03, ease none). Overshoot only where the pack's curve
  is spring (enter and grow apply it), never a wobble; a stamp or pop may use `back.out(1.4)`. The final state is
  true to scale. Hold it to the last frame.

## HyperFrames rules
- Root: `id="root"`, `data-composition-id="main"`, `data-start="0"`, `data-duration` = frames/30 exactly,
  `data-fps="30"`, `data-width="1080"`, `data-height="1920"`. Write frames/30 cut (not rounded) to 4 decimals: the
  renderer rounds up, so 113 frames is 3.7666 (3.7667 renders 114). One paused GSAP timeline at `window.__timelines["main"]`.
- Deterministic: no Math.random (seed it), no Date.now, no events. Drive anything computed from one clock tween's
  onUpdate so any seek lands on the right state.
- Never pair a CSS transform with a GSAP tween on the same property; `fromTo` that starts later needs
  `immediateRender:false`; hidden initial states via `gsap.set` outside the timeline.
- No apostrophes in ids, no `<br>` in text.

## Commands (inside your card folder)
- Lint: `npx -y hyperframes@0.8.139 check` (0 errors).
- Snapshots: `npx -y hyperframes@0.8.139 snapshot --at <t1,t2,...> --no-end --describe false`.
- Render: `npx -y hyperframes@0.8.139 render -q delivery --quiet -o <id>.mp4`, then
  `ffprobe -v error -count_frames -select_streams v:0 -show_entries stream=nb_read_frames,width,height,r_frame_rate -of csv=p=0 <id>.mp4`
  must report 1080,1920,30/1 and your exact frame count.
- Look at your own work: frames at every beat tiled into a contact sheet, judged like a senior motion designer;
  one frame with `class="debug"` on #root to prove the caption band is empty (remove it before rendering).
- `check` samples contrast mid-entrance too: a warning on an element that is still fading in is noise when its final
  state passes. Say so in your report rather than bending the motion.

## Two phases
1. **Storyboard**: build the card, then save `still.jpg` (the final state, 1080x1920) and report its beats. Stop
   there unless your prompt says to render; the creator comments on the storyboard first.
2. **Render** (after their notes): apply them, render the mp4, verify, report.

## Report (short)
The mp4 or still path, exact frame count, every visible event with its card time (for sound design), and anything
you were unsure about. Don't restate the brief.
