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
