# Building pages and UI from an aesthetic

The wiki gives motifs, colours and mood. It does not give a layout. These rules close that gap.
They are design judgement, not wiki content.

## 1. Plan before code (write these down, briefly)

- **Look first.** See 2-3 pictures of the aesthetic (the user's references, or `get_moodboard_images` with
  `include_image_blocks`, `limit` 3). If none load, ask the user for some; wiki text alone does not show the
  look. Note how they use photography, type, colour and layering, and build from that.

- **One concept**: a printed or made object of that world (timetable, record sleeve, seed catalogue, arcade
  cabinet). Take its whole format from it: grid, order, hierarchy, how it sets type. A hero, menu, text
  block, list and info box with that theme painted on top is still the default landing page.
- **One signature element**: the single thing someone would remember. Spend most of the effort there and
  keep the rest quieter.
- **Type**: a display face that belongs to the period and a text face that stays readable. Name both.
- **Palette roles**: background, surface, text, accent, highlight. Accent stays under about 10% of the area.

Unless the user or their brand asks for one, these common AI-generated looks are not a choice. Blur, glow or bokeh belong
in a photo the references show that way; faked with CSS shapes they read as generated.

- cream background, high-contrast serif and terracotta accent;
- near-black page with one acid-green or vermilion accent;
- identical rounded cards with the same soft shadow, gradient washes, blurred glows, particle rain or stars;
- a huge tight sans headline over a dark, glowing full-screen picture;
- small all-caps label above every heading, pill above the headline, one italic or coloured headline word;
- numbered sections that are no sequence, arrows on every button, everything fading in on scroll.

## Draft first, then finish

A build takes minutes, so let the user see it early. As soon as the plan stands, write the page with its real
structure, copy, fonts and colours; a missing photo is a plain labelled box of the final size. Render one
screenshot, send it as a draft with one line on what comes next, and carry on without waiting for an answer.
Then add photos and run the checks below. The draft lowers no bar for the final page. Skip this where you can
only answer once, at the end.

## 2. Type

- Never leave the look to system defaults (`Georgia`, `Times`, `Arial`): they differ per machine and date
  the result. Embed or link real webfonts whose licence allows it (e.g. OFL via Fontsource) and keep a
  fallback stack.
- Not `Inter`, `Space Grotesk` or `Instrument Serif` by habit: name why the face fits the object.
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
- For figurative imagery, use a `redistributable: true` image or the user's own; otherwise
  leave a clearly labelled placeholder.
- If the style is carried by photography and the user gave no photos, find them yourself when you can search
  and download: a free-licence source (e.g. Unsplash), never the wiki gallery. Prefer one shoot or one light so
  the pictures belong together. Do not wait out a rate limit (HTTP 429) or retry: switch source at once
  (Wikimedia Commons throttles hard, so do not start there). Fetch small previews of the candidates together and
  look at them in one go; after two rounds of searching take the best. Use the pictures as that world did
  (full bleed, crop, type behind a cut-out head), and list each source in the credits file. If you cannot get photos, ask for them and say what they should show.
  Do not imitate one (scenery from gradients and dots); without photos, say that the result will be far from
  the style.

## Copy

- State facts in full sentences: what, when, where, how much. No mood lines, metaphors or headings that
  play on the theme. Mark invented details as placeholders.

## 5. Legibility and mobile

- Text contrast at least 4.5:1 (3:1 from 24px). Check small print and text on gradients.
- Decoration never crosses text. No horizontal scrolling at 390px width.
- Visible `:focus-visible` style; honour `prefers-reduced-motion`.
- Credits (author, licence, source, the wiki line) go in a file next to the design, not into it. Show a credit on
  the design only when a licence requires it for what the design shows (e.g. CC BY, CC BY-SA), and keep it readable.

## 6. Check it before delivering

First run the page checker from this skill's folder, if `node` is there:

```bash
node <skill folder>/scripts/check_page.cjs page.html
```

It renders at 1280px and 390px and reports overflow, background gaps, broken requests, fonts that fell back and
console errors, plus warnings for system fonts, contrast and overlaps. Fix every ERROR and judge each warning.
Keep a system font only if you chose it on purpose for the period; say so. Exit code 3 means Playwright is missing:
do not install it unasked, check by eye instead.

Then look at the two screenshots it wrote (without the checker, render at desktop and phone width yourself). Check:

1. Overlaps, clipped letters, horizontal scroll, lonely wrapped words.
2. Did the webfonts load, or is this a fallback?
3. Squint test: is the signature element the first thing seen?
4. Would this page still fit if the aesthetic's name were swapped for another? Then it is too generic.

5. Would a stranger call it AI-made? Name the three weakest spots in the screenshot and copy, and fix them.
   If the look still rests on effects, change the concept instead of polishing it.

Collect what the checker and both screenshots show, fix it all in one pass, then render again. If a third
round would only polish, deliver and name the open point. If nothing can render the page, say that it was not visually checked.
