# Design rules

These rules describe the look and behavior of the window and the report. They come from the approved mockup of 2.0.0, the owner's reviews, the layout rules of his guide pages, and his app Molt, which 3.0.0 follows for layout and polish. Read the rule before changing the part it covers.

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

- The window uses Google Sans Flex for text and headings and Google Sans Code for addresses. Both ship with the app under names of their own (`gui/fonts`, made by `tools/make_fonts.py`), so the window looks the same on Windows and Linux. The code font has digits of equal width, and the pair spacing between digits is removed, because it pulled the dots of IP addresses together. The report uses the same fonts, cut down to the letters it needs (`reportkit/fonts`). Digits of equal width stand only in columns of numbers. In names and large numbers they would pull the figures apart.
- Spacing follows a 4 px grid: 4, 8, 12, 16, 24, 32, 48.
- A heading sits closer to its content than to the block above it.
- Text stops at about 72 characters per line. Each sentence of a note starts on its own line (`Para`, `theme.lines()`).
- Scale: the report uses 14 px for body text, 12 px for tables and controls, and 11 px for labels. Nothing goes under 11 px. The owner approved this compact scale on 23 December 2026, on desktop and phone. More information fits on a screen, and there is less to scroll. Do not enlarge it.
- Cards beside each other have similar heights. An empty area of more than 24 px beside a taller card is filled with a companion card or avoided with another pairing.

## Material and light

- Cards are glass over a slow field of light in the brand colors (`LightField`). The field is drawn at a third of the size and 15 times a second, which looks the same and costs a quarter.
- Each card has a lit edge and a highlight at the pointer. The highlight and its layers exist only while the pointer is over the card (`GlassSurface`).
- In the report, only the floating bar blurs what is behind it. Its cards are frosted without a blur, because a blur behind them changed nothing visible and slowed scrolling.

- What floats over the page (`FloatGlass`: the start bar, the dialogs, the reminder) shows the page through it, blurred and bent at the edge. Everything else is a normal card. Without a graphics card, with transparency off or with reduced motion, it is a solid pane.
- While a dialog is open, the window behind it is blurred through a layer of the shell. The layer always has the window's size, also while the window is resized.
- Icons are line drawings in `parts/icons.js`, drawn by `Glyph`. No icon comes from a font of the system.
- Everything has to work with Qt 6.11, the version of Fedora 44. A line with a gradient, for example, needs 6.12 and is drawn as an area instead.

## Motion

- `gui/motion.py` holds the durations. Three modes: full, reduced (Windows "Animation effects" is off: only fades), and off (for screenshots).
- Pages slide in from their side of the sidebar. Cards enter from the top down. Cards below the fold are there from the start, because a card that waits for the scroll position can stay invisible.
- Motion explains something: where a page came from, that a value changed, that a press was received. Loops (radar, light, live tiles) stop with Battery Saver.
- Animate position, scale and opacity. Do not animate a size that makes the page lay out again on each frame.
- A list builds in steps, the visible part first, so opening a page never blocks a frame for long.

## The window's layout

- **One line per choice.** A choice is a `Fold`: icon, title, what is chosen now, and a chevron. A press opens it in place. There are no boxes inside boxes.
- **One main button per page** (`MainButton`). On the Test page it lives in a panel of about 240 px at the right. Below 1,060 px of width, the panel becomes a floating bar at the bottom, and the page fades out under it.
- **Scrolling** goes through one handler (`Wheel`, used by `Page`). It works over every part of a page, and a wheel over a list inside a page scrolls the page when the list is at its end.
- **Results** keep the name of the test and the views (overview, charts, all numbers) in place while the cards scroll.
- It works from 480 x 400 to a full 4K screen, at Windows scaling of 100% to 250% and text sizes of 100% to 225%. `gui/layoutcheck.py` checks all pages at eight combinations for cut or overlapping text.
- A narrow window turns columns into rows. Wide tables and charts scroll sideways and keep a readable size.
- A disabled button has a reason beside it.
- **Everything that can be pressed** is at least 24 px high and wide, and nothing lies over it. A press counts when it slides a little. The layout check looks for buttons that a mouse cannot reach.

## The report

- One HTML file. It works offline, without scripts, on a phone, and in print.
- All data is present: every server, every domain, and every number the app has.
- It follows the window: a sidebar with the sections, and the views overview, charts and all numbers at the top. Under 1,160 px, a floating bar with a list of sections replaces the sidebar.
- Scripts add the views, sorting, filters, the floating bar, tips and entrances. The page holds the same data without them, with the three views below each other.
- Layout rules for a screen size are written as `screen and (...)`. Print has its own block. It is A4 landscape on white paper in light and dark mode. All views follow each other, the details are open in two columns, and the sidebar, the bar and the light are gone.
- On a phone, wide charts and tables scroll inside their card.
- A bar chart's axis stops at a readable value. A server far beyond it gets a bar to the edge and its number.

## Checking

- `python tools/check_all.py --with-layout` finds cut and overlapping text.
- Set `RESOLVENT_SHOTS=<folder>` during a layout check for pictures of every page, and look at them.
- The window test (`--ui-test`) presses with mouse events at the place where a button is drawn, never by calling the code behind it. On GitHub, the presses come from the mouse of the system (`gui/hands.py`, `tools/click_check.py`).
- For the report, look at 1440, 1024 and 440 px, light and dark, print, and with scripts turned off.
