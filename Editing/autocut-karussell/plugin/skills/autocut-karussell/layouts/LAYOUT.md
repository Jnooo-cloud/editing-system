# New layout: from a slide they love to a layout on their board

The creator saw a carousel slide they love. They send a screenshot. You rebuild its structure as their own layout:
their fonts, their colours, their words and photos. They see the reference next to your test slides on one review
board and say Keep, Fix or Drop. A kept layout sits on their board next to Photo, Solid, Screenshot, Notes and Tweet,
and new carousels use it when a slide fits.

What they do: send, review, use. Everything else here is yours to do quietly. Never show them CSS, JSON or the
screenshot sheet, and never ask a question this file answers.

`LY` = `PY KIT/layouts/layout.py` (with the same `AUTOCUT_KIT_HOME=... AUTOCUT_KARUSSELL_HOME=...` prefix as every command in
SKILL.md when Autocut Kit isn't in `~/autocut-kit/`). Layouts live in `HOME/layouts/<id>/`, outside the kit: updates never
touch them. One layout per run.

## 1. Take the request
- They need one slide: a screenshot (or a saved image of it). A screenshot of a whole post with several slides
  showing: ask which one, in one line. A link only: open it if this host can; if you can't get the image, ask for a
  screenshot in one line, nothing else.
- Pick a short id for what it is (`quote-card`, `big-number`, `list-checks`): lowercase, dashes, not a layout they
  already have (`LY list`). Then `LY new <id> <image>`.
- Say how long it takes, once: "About 10 minutes. I'll send one board to look at."

## 2. Study it, then be honest
Look at the reference at full size. Write `HOME/layouts/<id>/BREAKDOWN.md`:
- the regions, top to bottom, with positions and sizes as a share of the slide's width (that's `cqw` below);
- each piece of type: size, weight, case, line height, alignment, which role (headline, label, body, note);
- colours by role (background, text, accent, lines), not by value;
- the image: full-bleed photo, a framed image, or none; its crop and corners;
- decoration: rules, boxes, numbers, icons, tabs, stickers, app UI;
- the one idea that makes it work.

**Can it be built?** Type, boxes, frames, lines, shapes, simple icons (inline SVG), app-style UI, a photo or a
framed image: yes. A drawing or chart that changes on every slide, 3D, AI-made pictures, stock art they'd have to
supply: no. If it can't, say so in one or two plain lines, offer the closest thing you can build, and wait for a yes.
If it can, don't announce it; build.

## 3. Build it: `HOME/layouts/<id>/layout.json`
```json
{"id": "quote-card", "label": "Quote card", "image": "none", "hide": ["nt"], "align": false, "y": false, "flow": false,
 "use_for": "one line they said that stands on its own, often Hook 2 or the last body slide",
 "css": "...", "chrome": "...", "status": "draft", "source": "ref.png"}
```
- `label`: the button on their board, 1 to 20 characters.
- `image`: `photo` (full-bleed `.bg`), `shot` (the framed `.shot` box) or `none`.
- `hide`: text layers this layout never shows (`eb`, `sb`, `nt`; the headline always shows).
- `align`: false when the layout has one fixed alignment (hides the Align buttons). `y`: true when the text block
  should stay draggable up and down (uses `var(--y)`); when it's false, set `.stack`'s `top` yourself (a slide's
  own `--y` is left over from other layouts).
- `flow` (with `"image": "shot"`): true puts the framed image inside the text column, between the headline and the
  sub, so a long headline pushes it down instead of running into it. Use it whenever text sits above and below
  the image; size it with `.shot { height: ... }`.
- `use_for`: when a carousel should use it, in a sentence. The carousel writer reads this.
- `css`: rules for the slide, nested: the whole thing is wrapped in `.slide.k-<id> { ... }`, so write `.stack { }`,
  `.hd { }`, `& { background: ... }`, `&.light .hd { }`.
- `chrome`: optional HTML for decoration (bars, frames, numbers, icons as inline SVG, labels). Placed over the
  background and under the text; give `.lchrome` a `z-index: 4` in the CSS to put it on top. `{{name}}`,
  `{{handle}}`, `{{avatar}}` (an image path, may be empty) and `{{initial}}` fill in with theirs.

**The slide you're styling** (inside `.slide`, which is `&`):
- `.bg` full-bleed photo; `.shade` the dimming over it (uniform; `display: none` to drop it); `.tex` their texture.
- `.lchrome` your decoration (absolute, the whole slide).
- `.shot` the framed image box (absolute; set `top`, `left`, `right`, `height`), its `img` fills it.
- `.stack` the text block: absolute, `left: 9cqw; right: 9cqw; top: var(--y); transform: translateY(-50%)`, a grid
  holding `.eb` (eyebrow, small italic display), `.hd` (headline), `.sb` (sub line), `.nt` (handwritten note), in
  that order. Ignore `.who`, `.dgw`, `.tmedia`. Reposition it with `top`/`bottom` and `transform: none`.
- `.handle` their @handle, bottom left. `.grip` the drag handle (hidden unless `y` is true).
- On the slide: `.light` for the light tone (dark is the default), `.r45` for 4:5 (otherwise 3:4), `.al-c/.al-r/.al-j`.
- Size everything in `cqw` (1% of the slide's width). The slide is 133.3cqw tall at 3:4 and 125cqw at 4:5, so
  anchor things from the top and the bottom rather than assuming a height.
- Their colours: `var(--s-dark)`, `var(--s-light)`, `var(--s-gold)` (their accent). Their fonts: `var(--display)`,
  `var(--sans)`, `var(--mono)`, `var(--hand)`. Headline size: `calc(var(--fs) * 1cqw)`, so A+ and A- keep working.
- In the headline and sub: `*words*` is `em` (their display italic), `**words**` is `b`, `==words==` is `mark` (the
  highlight, colour `rgb(var(--hl))`).

**Copy the mechanism, not the surface.** Keep the structure, the proportions, the hierarchy and what makes it work.
Make it theirs: every colour a role mapped to their palette, every font their font, their handle, their photos. Never
their logo, name, watermark, words, or a signature icon of the original creator.

**What survives the export** (their iPhone saves PNGs with Safari's engine): `check` refuses `border-radius` (use
`clip-path: inset(0 round 3cqw)` or `clip-path: circle()`), two gradients in one background (one per layer, the
second on `::before`/`::after`), blend modes, backdrop filters, `position: fixed` and remote images. Images the
layout needs go in its folder and the CSS uses `url(img/layouts/<id>/<file>)` (only files used that way are
published). No gradients,
glows or glassmorphism unless the reference has them; no em dashes in anything you write.

## 4. Test it on their material
- `HOME/layouts/<id>/test.json`: `{"images": ["<photo path>", ...], "slides": [<d>, <d>, <d>]}`. Three slides in the
  shape the layout is for, using their own words: lines from their latest carousel (`HOME/carousels.json`) or reel.
  Make one of them the longest line you'd realistically use. Photos (for `photo` or `shot` layouts): one or two of
  their frames from `HOME/board/img/`. A slide's `img` counts from 0 in your `images` list. Tones alternate dark and
  light unless you set `tone`.
- `LY check <id>` until it prints OK. `LY review <id>` builds the review board: their slide first, then yours.
- `LY shot <id>`, then read `HOME/layouts/<id>/review.png` at full size. Compare every test slide with the reference:
  proportions, hierarchy, spacing, alignment, nothing cut off or overlapping, both tones readable. Fix and repeat
  until you'd keep it yourself. `NO_BROWSER`: open the review board and check it there.

## 5. Show them (one board)
- **Claude artifacts**: copy `HOME/layouts/<id>/review/board/` into your scratch folder and publish its
  `index.html` with every file under its `img/`, no capabilities. Save the link as `review_url` in layout.json; a
  Fix republishes to it. Edits made on this board aren't saved, which is fine: it's for looking.
- **Anywhere else**: `PY KIT/board/serve.py --home HOME/layouts/<id>/review --port 8766 --no-open` in the background,
  and send `http://127.0.0.1:8766`.
- In the same message: one line on what it is, the link, then: "The first slide is the one you sent, the rest are
  yours. Tell me **Keep**, **Fix** (and what to change) or **Drop**." Then stop.

## 6. Their verdict
- **Keep**: `LY keep <id>`. It marks it kept and rebuilds their board; publish the board as in SKILL.md step 5,
  adding any `img/layouts/<id>/...` files it prints. Tell them in two lines: it's under Image > Layout on their board,
  and new carousels use it where it fits (or say "use my <label> layout").
- **Fix**: apply their note, `check`, `review`, `shot`, republish to the same link. Same board, new version.
- **Drop**: `LY drop <id> <their reason>`. One line: it's dropped. The log stops you offering the same thing again.
