# Writing the carousel

## Shape
- **Hook 1, Hook 2, body, optional CTA.** 6 to 10 slides.
- **Two hooks** because Instagram sometimes opens a carousel on slide 2 for people who scrolled past it. Each hook
  has to work cold as the first thing someone sees. Hook 1 is usually the reel's own opener; Hook 2 is a different
  door into the same payoff.
- **Body:** one idea per slide. A numbered eyebrow (`01`, `02`) when it's a list. The headline states the idea; the
  sub line gives the proof, the cost or the example.
- **CTA (optional):** use the reel's own ask if it had one ("Comment EDIT"). Never promise something the creator
  doesn't send. No ask is fine; a last slide that lands the point is fine.
- Break up long runs: switch between photo, dark solid and light slides every 2 or 3 slides.
- **Notes and Tweet slides** are for a change of pace, at most two per carousel. Notes fits a list, steps or a
  checklist ("the 3 things I changed"). Tweet fits one sharp line or opinion, often Hook 2 or a body punch line.

## Words
- **Their words.** Lift lines from the finished edit or the dictated idea; trim them, don't rewrite them in your
  voice. Keep their phrasing, slang and numbers.
- Headline at most 12 words, everything else on the slide at most 14 (the board turns the count red past that).
- `*word*` sets 1 to 3 words in the accent italic serif: the word that carries the slide. `**word**` is bold in the
  sub line. One accent per headline.
- `==words==` highlights a phrase: the iPhone highlighter on Notes and Tweet slides, a marker stroke on the rest. At
  most one per slide, on the words that carry it. Notes and Tweet ignore `*accent*` (they look like the apps).
- `→` at the end of a hook's sub line says "swipe".
- Numbers: only what they said. Write the number as a number (`26%`, `2.2 million`). Word it so it can't be
  misread (say "of visitors" if that's what it was). Flag every one: `why` contains `CONFIRM: <number>`.
- Lines you add (a takeaway, a bridge, a CTA they didn't say): `MY READ` in the `why`.
- No em dashes. No "it's not X, it's Y". No "here's the thing". No hashtags on slides.

## Slide fields (`d`)
| field | values | notes |
|---|---|---|
| `kind` | `photo`, `solid`, `shot`, `notes`, `tweet` | photo = full-bleed frame; solid = colour; shot = an image framed on colour (screens, posts); notes = an iPhone note; tweet = a post card with their name, handle and headshot |
| `img` | index into the carousel's `images` | |
| `tone` | `dark`, `light` | solid and shot slides |
| `tex` | `grain`, `coarse`, `grid`, `dots`, `lines`, `none` | `light` + `grid` is the graph-paper look |
| `y` | 0 to 100 | where the text block sits. Photo slides: 72 to 78 when the face is high; 20 to 26 when the face is low. Check against the frame |
| `center` | true | centred text (CTA) |
| `eb`, `hd`, `sb`, `nt` | text | eyebrow, headline, sub line, handwritten note |
| `fs` | number | text size override; leave it out normally |
| `bw` | true | black and white photo |
| `sb` on `notes` | lines | `1. ` lines make a numbered list, `- [x] ` / `- [ ] ` a checklist, `- ` bullets, anything else a paragraph; a blank line between blocks. `hd` is the note's title, `eb` the small date line above it (leave it out unless they gave a date) |
| `bars` | false | `notes`: hide the Notes app bars |
| `hd`, `sb` on `tweet` | text | the post, one paragraph each. No `eb` or `nt` |
| `tm` | true | `tweet`: the slide's photo (`img`) under the post |
| `ver` | true | `tweet`: the verified tick. Only if they're verified |
| `hlc` | `yellow`, `gold`, `mint`, `pink`, `purple`, `blue`, `orange` | highlight colour; leave it out for the default |

Every slide also has `role` (`Hook 1`, `Hook 2`, `Body`, `CTA`) and `why`: one sentence on why the slide works,
plus `CONFIRM` / `MY READ` flags. The creator sees the `why` on the board.

## Versions
Each version takes a different angle on the same material: steps vs the story vs the mistake vs the result. Label
it with `angle`. Best version first. Don't make two versions that only differ by one hook.
