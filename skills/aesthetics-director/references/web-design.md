# Building pages and UI from an aesthetic

The wiki gives motifs, colours and mood. It does not give a layout. These rules close that gap.
They are design judgement, not wiki content.

## 1. Plan before code (write these down, briefly)

- **One concept**: a real object or format of that world the page behaves like (playbill, record sleeve,
  seed catalogue, arcade cabinet). The structure comes from it. A centred hero, three equal cards and a
  button is the default to reject unless the object really looks like that.
- **One signature element**: the single thing someone would remember. Spend most of the effort there and
  keep the rest quieter.
- **Type**: a display face that belongs to the period and a text face that stays readable. Name both.
- **Palette roles**: background, surface, text, accent, highlight. Accent stays under about 10% of the area.

Unless the brief or the aesthetic itself calls for one, these common AI-generated looks are not a choice:

- cream background, high-contrast serif and terracotta accent;
- near-black page with one acid-green or vermilion accent;
- identical rounded cards with the same soft shadow, gradient washes, blurred glows;
- small all-caps label above every heading, pill above the headline, one italic or coloured headline word;
- numbered sections that are no sequence, arrows on every button, everything fading in on scroll.

## 2. Type

- Never leave the look to system defaults (`Georgia`, `Times`, `Arial`): they differ per machine and date
  the result. Embed or link real webfonts whose licence allows it (e.g. OFL via Fontsource) and keep a
  fallback stack.
- Contrast the sizes: the headline at least 4x the body size on desktop. Use `clamp()` for fluid sizes.
- Body text at least 16px, lines of 45-75 characters. Letter-spacing only on short capitals.
- Set numbers, prices and times with `font-variant-numeric: tabular-nums` where they line up.

## 3. Layout and texture

- Use one spacing scale. Vary rhythm between sections; not every block gets the same box.
- Break the symmetry on purpose once, or commit to symmetry because the period did.
- Texture (paper, grain, print offset) comes from CSS or inline SVG and stays behind the text.

## 4. Illustration

- Draw only what can be drawn well: geometry, patterns, borders, lettering, repeated ornaments.
  A crude icon of an engine or an insect looks worse than none.
- For figurative imagery, use a `redistributable: true` image or the user's own, with credit; otherwise
  leave a clearly labelled placeholder.

## 5. Legibility and mobile

- Text contrast at least 4.5:1 (3:1 from 24px). Check small print and text on gradients.
- Decoration never crosses text. No horizontal scrolling at 390px width.
- Visible `:focus-visible` style; honour `prefers-reduced-motion`.
- Keep attribution readable.

## 6. Check it before delivering

First run the page checker from this skill's folder, if `node` is there:

```bash
node <skill folder>/scripts/check_page.cjs page.html
```

It renders at 1280px and 390px and reports overflow, background gaps, broken requests, fonts that fell back and
console errors, plus warnings for contrast and overlaps. Fix every ERROR and judge each warning. A system font
chosen on purpose for the period is the one error you may keep; say so. Exit code 3 means Playwright is missing:
do not install it unasked, check by eye instead.

Then look at the two screenshots it wrote (without the checker, render at desktop and phone width yourself). Check:

1. Overlaps, clipped letters, horizontal scroll, lonely wrapped words.
2. Did the webfonts load, or is this a fallback?
3. Squint test: is the signature element the first thing seen?
4. Would this page still fit if the aesthetic's name were swapped for another? Then it is too generic.

Fix and render again. If nothing can render the page, say that it was not visually checked.
