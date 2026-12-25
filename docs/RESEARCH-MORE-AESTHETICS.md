# Research: more aesthetics beyond the wiki

Accessed 2026-12-25. Names: [research/aesthetics-candidates.csv](research/aesthetics-candidates.csv).
(P) = the source's own page or data, (S) = secondary. "Judgement" marks our own view.

## Summary

- **Best addition: the Getty Art & Architecture Thesaurus (AAT).** Largest list we could count, free of copyright
  limits, queryable, and strong where the wiki is weak: historical and non-Western styles.
- **CARI adds almost nothing new.** 81 of its 90 aesthetics are already on the wiki's list, and its terms do not
  offer open reuse.
- **Wikidata is the next candidate**, also CC0, but its size could not be counted from here.
- **The CSV holds 1,905 names**; 1,597 have no match on the wiki's A-Z list. That number is an upper limit for "new",
  and most of it is art history (dynasties, pottery styles, schools), not internet aesthetics.
- **There is no complete list.** New internet aesthetics appear constantly; the wiki stays the best source for them.

## A. Sources

### Getty AAT, Styles and Periods facet

- Size: 6,086 concepts, counted with our own query on the endpoint; 2,350 of them are also typed as nationalities,
  which leaves 3,736 (P: https://data.getty.edu/vocab/sparql).
- 3,041 of those 3,736 have a scope note, i.e. a short description (P: same endpoint, own query).
- Each record has a label, terms in several languages, a parent and usually a scope note. The Art Deco note, for
  example, gives its decades as prose (P: https://vocab.getty.edu/aat/300021426). Images: not found.
- Licence: CC0. Getty asks for credit but does not require it (P: https://data.getty.edu/vocabularies/docs/). Fits
  an MIT / CC BY-SA project.
- Access, all listed on that page (P):
  - SPARQL: `https://data.getty.edu/vocab/sparql`
  - one record: `https://vocab.getty.edu/aat/300021426.json`
  - full CSV: `https://www.getty.edu/research/vocabularies/static/aat_full.csv`. The page marks downloads "In
    Progress"; we did not test this file.
- Overlap: 94 of the 1,364 AAT names in the CSV match the wiki.
- Noise: the facet also contains religions, political ideologies, geological eras and rulers' reigns
  (P: same endpoint, own query).

### Consumer Aesthetics Research Institute (CARI)

- Size: 90, counted by scrolling the index to its end (P: https://cari.institute/aesthetics).
- Entries can carry dates, a description, name coiners, researchers and an image board
  (P: https://cari.institute/aesthetics/frutiger-aero).
- Licence: none stated. CARI discourages redistribution and says it is not a source of free assets
  (P: https://cari.institute/attribution-guidelines). API or dump: none mentioned (P: https://cari.institute/faq).
- Overlap: 81 of 90. Not matched: Contempo Eclectic, Corporate Scene, Corporate Synthwave, Corporate Vaporwave,
  Cyberbougie, Nouveau Organic, Radical Surrealism, Ultramodern Revival, Urban Grunge.

### Wikidata

- Size: not found. The query service refused our browser because of its user-agent policy, and the fetch tool could
  not open it. We did not try to get around that.
- Licence: CC0; crediting Wikidata is requested, not required. It offers SPARQL, an API and full dumps
  (P: https://www.wikidata.org/wiki/Wikidata:Data_access). The endpoint we tried is `https://query.wikidata.org/sparql`.
- Rules for scripts: send a proper User-Agent, limit parallel requests, and pause on HTTP 429 (P: same page).

### Wikipedia lists

- Seven pages read (S): [art movements](https://en.wikipedia.org/wiki/List_of_art_movements),
  [Western art periods](https://en.wikipedia.org/wiki/Periods_in_Western_art_history),
  [architectural styles](https://en.wikipedia.org/wiki/List_of_architectural_styles),
  [subcultures](https://en.wikipedia.org/wiki/List_of_subcultures),
  [cyberpunk derivatives](https://en.wikipedia.org/wiki/Cyberpunk_derivatives),
  [Japanese street fashion](https://en.wikipedia.org/wiki/Japanese_street_fashion),
  [internet aesthetics](https://en.wikipedia.org/wiki/Internet_aesthetic).
- Size: not found, because our copies were incomplete. The art-movement copy lacked B, C and E to I at least, and the
  category pages could not be opened. 352 names are in the CSV.
- Licence: not confirmed; Wikipedia's own licence pages could not be opened. Check it before importing any text.
- Overlap: 125 of 352.

### WikiArt

- Size: 189 movements and periods, as counted by the fetch tool, including Chinese, Korean, Japanese and Islamic
  periods (S: https://www.wikiart.org/en/artists-by-art-movement).
- Licence: its terms give no general reuse licence and mention no API (P: https://www.wikiart.org/en/terms-of-use).
  Names only.

### Tate art terms

- Size: the site states 461 terms, but only 29 were visible to us (P: https://www.tate.org.uk/art/art-terms).
- Licence: a copyright notice and no open licence on that page. Names only.

### SAH Archipedia (US architecture)

- It classifies its entries with AAT terms (P: https://sah-archipedia.org/styles?page=1), so it needs no separate import.

### Aesthetics Wiki, for comparison

- The A-Z list was read completely: 1,133 unique names, while the site header showed 1,159 pages
  (P: https://aesthetics.fandom.com/wiki/List_of_Aesthetics). The local index holds 1,177 articles (README).

## B. The CSV

| Source | Rows | Match on wiki | No match |
| --- | --- | --- | --- |
| Getty AAT | 1,364 | 94 | 1,270 |
| Wikipedia lists | 352 | 125 | 227 |
| CARI | 90 | 81 | 9 |
| WikiArt | 89 | 8 | 81 |
| Tate | 10 | 0 | 10 |
| **Total** | **1,905** | **308** | **1,597** |

A name found in several sources is listed once, in the order CARI, AAT, Wikipedia, WikiArt, Tate. Low counts further
down the table are therefore partly an effect of that order.

- **Selection from AAT.** Left out: nationalities, group headings ("Chinese textile styles"), reigns of Islamic rulers,
  religions, ideologies and geological eras. For Asia, Africa, Oceania, the Americas and the ancient world we took
  entries whose scope note mentions "style", then dropped most that only name a people. So the CSV is a selection, not
  the whole facet.
- **`in_wiki`** compares simplified spellings ("Cubist" = "Cubism") plus a few pairs matched by hand. Wiki redirects and
  "other names" were not checked, so some "no" rows will turn out to exist.
- **Names** are spelled as in the source, including Getty's own typos ("ceramic stlye"). AAT often uses adjectives.
- **Period and region** are filled only where the source gives them. For AAT they come from the branch the entry sits in.
- **Checks:** the file parses, every row has seven fields, no source ID occurs twice. "Renaissance Revival" appears twice
  on purpose (CARI and AAT mean different things). 20 random rows were compared with their source: 20 correct. Names
  were copied by hand from query results, so use the ID in `source_url` for an import, not the spelling.

## C. Recommendation (judgement)

### Import order

1. **Getty AAT.** Start with the post-1945 (94) and European (508) branches, then the Asian, Islamic and American ones. Import
   label, terms, scope note and parent. Skip entries without a scope note: a bare name helps no search.
2. **Wikidata**, once it can be queried with a proper User-Agent. Use it mainly for aliases, dates and links between
   sources. Count the classes first (art movement, architectural style, subculture, fashion style).
3. **Wikipedia introductions** for entries that AAT describes too briefly, after checking the licence.
4. **CARI, WikiArt, Tate: do not import.** Link to them, or ask CARI for permission. The nine missing CARI names could be
   suggested to the wiki.

### Fit with `src/ingest.py`

- **Source per entry.** `aesthetics` needs `source`, `source_id` and `license`. `wiki_url` is required today and should
  become a general `source_url`.
- **Attribution per entry.** `src/server.py` puts one fixed wiki line on every result, and `meta` stores one licence. Both
  would be wrong for AAT entries. The attribution rule in `SKILL.md` needs the same change.
- **Load order.** Wiki first, so its slugs win. Then match each AAT entry against slugs and `aliases`, using its other
  terms and a simple -ist/-ism rule.
- **On a match,** add the AAT text as an extra chunk to the wiki entry instead of creating a second one.
- **Do not match on name alone.** "Classic (Mesoamerican culture or period)" is not Classicism, and "Mannerist" is also a
  Greek vase painting style. Keep the qualifier in the slug.
- **Relations.** The AAT parent maps to the existing `parent_genre` / `subgenre` relation.
- **Thin entries.** AAT has no colour, motif or image fields that we saw. Rank such entries below full wiki articles
  and tell the user, or search quality drops for the briefs people actually type.
- **Setup.** The first start downloads one wiki dump. A second download should be optional, so a Getty outage cannot
  block installation.

## Open points

- Number of Wikidata entries; whether `aat_full.csv` is already available; Wikipedia's licence wording.
- Lists not checked: V&A, Cooper Hewitt, fashion glossaries, non-English Wikipedias.
- Many AAT entries are archaeological. Decide whether they serve the product before importing them all.
- The earlier questions (style recipes, cover art, skill structure) were stopped; no file was written for them.
