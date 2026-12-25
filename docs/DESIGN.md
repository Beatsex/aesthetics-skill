# Design

## How the tools behave

- Return only what was asked for: limited profile sections, image URLs instead of pixels by default.
- Errors say what to do next (similar slugs, the command to run).
- Missing data stays missing. No guessed colours, decades or relations.
- Everything works without the `embed` extra, only with weaker search.
- Every result built from wiki content carries the wiki URL or the attribution line.

## How an answer from the skill looks

The structure in `skills/aesthetics-director/SKILL.md` is the reference: pick, alternatives, palette, motifs,
application, sources. It reads as a direction someone can act on, and marks what comes from the wiki and what is
Claude's own judgement.

## How a demo page looks

Pages in `examples/` show what the skill makes possible.

- Recognisably that aesthetic without its name on the page: type, shapes, texture and layout, not only colours.
- Colours taken from the palette tool or the wiki's key colours.
- Self-contained: one HTML file, drawn with CSS or inline SVG, no hotlinked wiki images.
- Readable text contrast and a layout that holds at phone width.
- A screenshot with the same name sits next to each page.
