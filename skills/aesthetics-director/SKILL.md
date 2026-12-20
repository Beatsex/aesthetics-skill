---
name: aesthetics-director
description: Art-direction workflow built on the local Aesthetics Wiki MCP tools. Use when the user wants to find, compare, or apply a visual aesthetic or "vibe" (cottagecore, vaporwave, dark academia, y2k ...) to a moodboard, website or UI theme, brand, game world, outfit, or interior; asks which aesthetic fits a description (English or German); wants an exact colour palette or hex codes; or asks how aesthetics relate (subgenres, lineage, neighbours).
---

# Aesthetics Director

Turn a vague "feel" into a concrete, sourced creative direction using the `aesthetics-wiki` MCP server
(tools: `search_aesthetics`, `get_aesthetic_profile`, `traverse_aesthetic_graph`, `compare_aesthetics`,
`get_moodboard_images`, `extract_color_palette`). If those tools are not available, say so and stop: do not
invent wiki facts or hex codes from memory.

## Workflow

1. **Search first.** Call `search_aesthetics` with the user's brief. Pass the brief as written (the index is
   English, but German vibe descriptions work when the semantic index is built; if results look off for German,
   retry with an English paraphrase). Use `decade`, `color`, `category` filters when the user names them.
   Take the top 3-5 candidates; do not stop at the first hit.
2. **Verify the neighbourhood.** For the strongest candidate(s) call `traverse_aesthetic_graph`:
   `relations: ["subgenre", "parent_genre"]` to find a more precise variant or parent, and
   `["preceded_by", "succeeded_by"]` for lineage. Prefer the most specific aesthetic that still fits; name the
   alternatives you rejected and why in one line each.
3. **Read only what you need.** `get_aesthetic_profile` with `sections` limited to the task:
   web/UI/brand/interior -> `["profile", "visuals"]`; clothing -> add `"fashion"`; audio -> `"music"`;
   story or game world -> `"history"`, `"philosophy"`, `"media"`. Check `available_sections` before asking for
   others. Never request `["all"]` unless the user asks for the full article.
4. **Compare when torn.** Two finalists -> `compare_aesthetics`; use shared and unique motifs/colours to justify
   the pick, and to suggest a deliberate blend (e.g. "A for structure, B for palette").
5. **Colours come from the tool, not from memory.** Always call `extract_color_palette` (with `slug`, or with
   the user's own `image_url` / `local_path`) before stating hex codes. Report the extracted hexes with their share
   and Tailwind match, and mention the wiki's declared `key_colours` alongside. If the two disagree (photos carry
   skin, sky, shadow), say so and let the declared colours steer accent choices and the extracted ones steer
   backgrounds/neutrals. Never present a made-up hex as "the" palette.
6. **Images: metadata by default.** `get_moodboard_images` returns URLs and licences without loading pixels.
   Only set `include_image_blocks: true` when the user wants a visual critique or moodboard review, with a small
   `limit` (2-4) and `width` 448. Images stay in context and are re-billed every turn, so suggest a fresh chat
   afterwards if the conversation will continue for long.
7. **Deliver a direction, not a dump.** Use the structure below.

## Output structure

- **Pick**: aesthetic name (+ decade) in one sentence, and why it fits the brief.
- **Alternatives / blend**: 1-2 runners-up with the deciding difference.
- **Palette**: 5 colours as `#hex - role (background / surface / text / accent / highlight)`, from the tool.
- **Motifs & materials**: 5-8 concrete items from the profile (not generic adjectives).
- **Application**: 3-6 specific decisions for the user's medium (type style, layout density, imagery, texture,
  copy tone, soundtrack...). Mark what is wiki-derived and what is your own design judgement.
- **Sources**: wiki links (below).

## Rules

- **Attribution (required).** Wiki text and facts are CC BY-SA 3.0 (Aesthetics Wiki contributors). End every
  answer that uses them with the `url` of each aesthetic used and this line:
  `Source: Aesthetics Wiki (https://aesthetics.fandom.com), CC BY-SA 3.0.` Paraphrase rather than paste long passages.
- **Image licences.** Only images with `redistributable: true` (PD, CC-BY-SA, self, Wikimedia, other-free) may be
  recommended for reuse. `Fairuse`, `Permission` and `unknown` images are for reference/critique only: never
  suggest shipping them in the user's product; suggest commissioning, photographing, or licensing instead.
- **No guessing slugs.** If a tool says "No aesthetic ...", use the suggestions it returns or search again.
- **Never pass base64** to any tool; image inputs are a local path or an http(s) URL.
- **Be honest about thin data.** Some articles have no infobox, no colours, or few images. Say what is missing
  instead of filling gaps with confident invention.
- **Keep it cheap.** Prefer few targeted calls over many: search -> traverse -> profile (limited sections) ->
  palette is usually enough.

## Building a page or visual from an aesthetic

Generated pages drift into the same generic look ("AI slop"). Avoid it structurally, not by taste:

- **Copy a real medium, not a website template.** Decide first what the artifact would have been in its era
  (lithograph poster, LP sleeve, newspaper page, OS window, zine...) and follow that medium's layout. Do not fall
  back to hero + three rounded cards + CTA button unless the aesthetic is itself a web/UI style.
- **Real material beats drawn clip-art.** Use images from `get_moodboard_images` with `redistributable: true`
  (hotlink their `thumb_url`; never copy Fairuse/unknown files into a repo). Use real typefaces: self-host OFL fonts
  that match the period. Never leave a design to system fallback fonts.
- **Banned unless the aesthetic calls for it:** glassmorphism cards, soft purple/blue gradients, emoji or generic
  icons, centred everything, marketing filler ("seamless", "elevate", "unlock"), invented statistics.
- **Period-true copy:** short, specific, in the voice of the medium; no slogans about "the future" unless the
  aesthetic is about that.
- **Verify by script, not by eye.** Run `node tools/check_page.cjs <page.html>` and fix every ERROR (overflow,
  background coverage, failed requests, font fallback). Treat contrast warnings below 4.5:1 for body text as
  errors. Only then look at one screenshot, once, for overall judgement.
