# Design rules

These rules describe the look and behavior of the window and the report. They come from the approved mockup of 2.0.0, the owner's reviews, and the layout rules of his guide pages. Read the rule before changing the part it covers.

## Principles

- The answer comes first, then the evidence, then the detail.
- Every number that is measured can be seen. A summary never hides a failure or an uncertain result.
- Glass, light and motion belong to the product. Performance work makes them cheaper and keeps them.
- Text is short. Charts and numbers carry the message.

## Color

`gui/theme.py` holds both palettes, and `reportkit/report.css` repeats them for the report. Each role has one meaning everywhere:

| Role | Meaning |
| --- | --- |
| Signal blue (`acc`) | Can be clicked, or is selected |
| Echo cyan (`cy`) | Live data |
| Ember (`ember`) | The recommended server, from the logo's arrow |
| Green (`grn`) | Faster than Automatic DNS |
| Amber (`amb`), red (`red`) | A warning, a failure |
| `s1` to `s8` | Chart series in this fixed order, checked for color vision deficiency. Automatic DNS is gray in bars and in the comparison of tests |

- Contrast by APCA against the real card color, light and dark: Lc 75 for body text, 60 for small interface text, 45 for large text.
- Color never carries a meaning alone. A shape, a sign or a word goes with it.
- A gradient shows light, a range of values, or progress.

## Type and spacing

- The window uses Segoe UI Variable. The report uses Bricolage Grotesque for headings and large numbers, Inter for text and JetBrains Mono for labels. All three are embedded with their licenses (`reportkit/fonts`).
- Spacing follows a 4 px grid: 4, 8, 12, 16, 24, 32, 48.
- A heading sits closer to its content than to the block above it.
- Text stops at about 72 characters per line. Each sentence of a note starts on its own line (`Para`, `theme.lines()`).
- Scale: the report uses 14 px for body text, 12 px for tables and controls, and 11 px for labels. Nothing goes under 11 px. The owner approved this compact scale on 23 December 2026, on desktop and phone. More information fits on a screen, and there is less to scroll. Do not enlarge it.
- Cards beside each other have similar heights. An empty area of more than 24 px beside a taller card is filled with a companion card or avoided with another pairing.

## Material and light

- Cards are glass over a slow field of light in the brand colors (`LightField`). The field is drawn at a third of the size and 15 times a second, which looks the same and costs a quarter.
- Each card has a lit edge and a highlight at the pointer. The highlight and its layers exist only while the pointer is over the card (`GlassSurface`).
- In the report, only the floating bar blurs what is behind it. Its cards are frosted without a blur, because a blur behind them changed nothing visible and slowed scrolling.

## Motion

- `gui/motion.py` holds the durations. Three modes: full, reduced (Windows "Animation effects" is off: only fades), and off (for screenshots).
- Pages slide in from their side of the sidebar. Cards enter from the top down, and cards below the fold enter when they scroll into view.
- Motion explains something: where a page came from, that a value changed, that a press was received. Loops (radar, light, live tiles) stop with Battery Saver.
- Animate position, scale and opacity. Do not animate a size that makes the page lay out again on each frame.
- A list builds in steps, the visible part first, so opening a page never blocks a frame for long.

## The window's layout

- It works from 480 x 400 to a full 4K screen, at Windows scaling of 100% to 250% and text sizes of 100% to 225%. `gui/layoutcheck.py` checks all pages at eight combinations for cut or overlapping text.
- A narrow window turns columns into rows. Wide tables and charts scroll sideways and keep a readable size.
- A disabled button has a reason beside it.

## The report

- One HTML file. It works offline, without scripts, on a phone, and in print.
- All data is present: every server, every domain, and every number the app has.
- Scripts add sorting, filters, the floating bar, tips and entrances. The page holds the same data without them.
- Layout rules for a screen size are written as `screen and (...)`. Print has its own block: A4 landscape, details open, no floating bar, no light.
- On a phone, wide charts and tables scroll inside their card.
- A bar chart's axis stops at a readable value. A server far beyond it gets a bar to the edge and its number.

## Checking

- `python tools/check_all.py --with-layout` finds cut and overlapping text.
- Set `RESOLVENT_SHOTS=<folder>` during a layout check for pictures of every page, and look at them.
- For the report, look at 1440, 1024 and 440 px, light and dark, print, and with scripts turned off.
