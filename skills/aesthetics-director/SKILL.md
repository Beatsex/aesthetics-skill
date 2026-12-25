---
name: aesthetics-director
description: Art-direction workflow built on the local Aesthetics Wiki MCP tools. Use when the user wants to find, compare, or apply a visual aesthetic or "vibe" (cottagecore, vaporwave, dark academia, y2k ...) to a moodboard, website or UI theme, brand, game world, outfit, or interior; asks which aesthetic fits a description (English or German); wants an exact colour palette or hex codes; asks for lighting (key light), camera angles, composition, visual or iconic styles, the look of a film director or video edit effects; or asks how aesthetics relate (subgenres, lineage, neighbours).
---

# Aesthetics Director

Turn a vague "feel" into a concrete, sourced creative direction using the `aesthetics-wiki` MCP server
(tools: `search_aesthetics`, `get_aesthetic_profile`, `traverse_aesthetic_graph`, `compare_aesthetics`,
`get_moodboard_images`, `extract_color_palette`). If those tools are not available, say so and stop: do not
invent wiki facts or hex codes from memory. If a tool says the index is still being built, tell the
user and try again in a minute.

## Workflow

The user is waiting: send calls that do not depend on each other together in one turn (both searches; then
graph, profile, palette and pictures of the pick), not one by one.

**Before searching.** If the brief is too vague to search (no mood, subject or medium to go on), ask at most two
questions; otherwise just start. An existing brand or design (logo, colours, type, codebase) wins: the aesthetic
only fills what it leaves open.

1. **Search first.** Call `search_aesthetics` with the user's brief. Write the query in English (the wiki is
   English): translate a German or other brief into concrete keywords first and answer the user in their
   language. Other languages only match when the optional semantic index was built. Use `decade`, `color`, `category` filters when the user names them;
   with nothing but a decade, colour or category to go on, leave `query` empty.
   Search ranks by matching words, so a fitting aesthetic may only come fourth or
   only for other words: run a second search worded differently (places, objects, mood; add `decade` when the
   brief names a time), read all hits, and pick up to 3 candidates by their motifs, not by their rank.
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
   If the tool fails or returns an empty palette (image host unreachable or blocking, no usable images), do not stop and do not retry: say so, take the
   declared `key_colours`, choose hexes for them yourself and label every one as your own design judgement.
6. **Images: metadata by default.** `get_moodboard_images` returns URLs and licences without loading pixels.
   Only set `include_image_blocks: true` to look at the style before building, or when the user wants a visual
   critique or moodboard review, with a small `limit` (2-4) and `width` 448. Images stay in context and are re-billed every turn, so suggest a fresh chat
   afterwards if the conversation will continue for long.
7. **Building something?** When the deliverable is a page, UI or other coded visual, read
   [references/web-design.md](references/web-design.md) first and follow it, including the page check.
   Then take a format, type and texture from the matching family in [references/families.md](references/families.md).
   For light (key light), angles, composition, type, colour, materials, visual or iconic styles, directors and edit effects, in any deliverable and for image prompts,
   use [references/looks/README.md](references/looks/README.md) and open only the list you need.
8. **Deliver a direction, not a dump.** Use the structure below.

## Output structure

- **Pick**: aesthetic name (+ decade) in one sentence, and why it fits the brief.
- **Alternatives / blend**: 1-2 runners-up with the deciding difference.
- **Palette**: 5 colours as `#hex - role (background / surface / text / accent / highlight)`, from the tool (if it
  failed: chosen from the declared colours and marked as such).
- **Motifs & materials**: 5-8 concrete items from the profile (not generic adjectives).
- **Application**: 3-6 specific decisions for the user's medium (type style, layout density, imagery, texture,
  copy tone, soundtrack...), among them one light and one composition for anything visual. Mark what is wiki-derived and what is your own design judgement.
- **Sources**: wiki links (below).

## Rules

- **Attribution (required).** Wiki text and facts are CC BY-SA 3.0 (Aesthetics Wiki contributors). End every
  answer that uses them with the `url` of each aesthetic used and this line:
  `Source: Aesthetics Wiki (https://aesthetics.fandom.com), CC BY-SA 3.0.` Paraphrase rather than paste long passages.
  A built design carries this line only if it shows wiki text; otherwise it goes in the credits file next to it.
- **Image licences.** Only images with `redistributable: true` (PD, CC-BY-SA, self, Wikimedia, other-free) may be
  recommended for reuse. `Fairuse`, `Permission` and `unknown` images are for reference/critique only: never
  suggest shipping them in the user's product; suggest commissioning, photographing, or licensing instead.
- **No guessing slugs.** If a tool says "No aesthetic ...", use the suggestions it returns or search again.
- **Never pass base64** to any tool; image inputs are a local path or an http(s) URL.
- **Be honest about thin data.** Some articles have no infobox, no colours, or few images. Say what is missing
  instead of filling gaps with confident invention.
- **Keep it cheap.** Prefer few targeted calls over many: search -> traverse -> profile (limited sections) ->
  palette is usually enough.
