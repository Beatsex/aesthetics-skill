import json
import sqlite3

import ingest


def test_slugify_and_filenames():
    assert ingest.slugify("Dark Academia") == "dark-academia"
    assert ingest.slugify("Tropicália") == "tropicália"
    assert ingest.clean_filename("[[File:x y.jpg|thumb]]") == "x y.jpg"
    assert ingest.clean_filename("<gallery>\nx.webp|\n</gallery>") is None


def test_split_values_respects_parentheses():
    assert ingest.split_values("Red, tones (brown, green)<br>white") == ["Red", "tones (brown, green)", "white"]


def test_split_values_keeps_quoted_items_whole():
    assert ingest.split_values('Tradition, "Old Money," understated class') == ["Tradition", '"Old Money"', "understated class"]
    assert ingest.split_values('"family," "individualism"') == ['"family"', '"individualism"']
    assert ingest.split_values('Red,"new money" attitude') == ["Red", '"new money" attitude']


def test_line_breaks_in_infobox_and_text_do_not_glue_words():
    art = ingest.parse_article("Beta", "{{Aesthetic|key_motifs=Plants<br>Dirt, soil<br />Roots</br>Tools}}\nOne<br/>two")
    assert ingest.split_values(art.infobox["key_motifs"]) == ["Plants", "Dirt", "soil", "Roots", "Tools"]
    assert "Onetwo" not in str(art.sections) and "One\\ntwo" in str(art.sections)


def test_counts_skip_talk_and_redirects(fixture_db):
    _, stats = fixture_db
    assert stats["articles"] == 4          # Talk page + redirect + File pages excluded
    assert stats["redirects"] == 1


def test_infobox_fields_use_real_parameter_names(conn):
    a = conn.execute("SELECT * FROM aesthetics WHERE slug='alpha-core'").fetchone()
    assert a["decade"] == "2010s"
    assert json.loads(a["colors_json"]) == ["Pink", "white", "Earthy tones (brown, moss green)"]
    assert json.loads(a["motifs_json"]) == ["Hearts", "stars"]
    assert json.loads(a["categories_json"]) == ["Girly", "2010s"]
    assert a["wiki_url"].endswith("/wiki/Alpha_Core")


def test_sections_are_chunked_without_noise(conn):
    sections = {r[0] for r in conn.execute("SELECT section FROM chunks WHERE aesthetic_id=1")}
    assert {"profile", "visuals", "fashion", "infobox"} <= sections
    assert not sections & {"references", "gallery"}
    text = " ".join(r[0] for r in conn.execute("SELECT text FROM chunks WHERE aesthetic_id=1"))
    assert "junk" not in text and "Needs work" not in text and "[[" not in text


def test_redirect_and_other_names_become_aliases(conn):
    aliases = dict(conn.execute("SELECT alias, aesthetic_id FROM aliases"))
    assert aliases["alphacore"] == aliases["a-core"] == 1


def test_edges_resolved_and_unresolved(conn):
    rows = conn.execute("SELECT relation, target_text, target_id FROM aesthetic_edges WHERE source_id=1").fetchall()
    rel = {(r["relation"], r["target_text"]): r["target_id"] for r in rows}
    assert rel[("related", "Beta Wave")] == 2
    assert rel[("subgenre", "Gamma Pop")] == 3
    assert rel[("related", "Ghost Page")] is None       # no article -> kept, unresolved


def test_images_have_license_and_hero(conn):
    imgs = {r["filename"]: r for r in conn.execute("SELECT * FROM aesthetic_images WHERE aesthetic_id=1")}
    assert imgs["Alpha.jpg"]["is_hero"] == 1 and imgs["Alpha.jpg"]["license_tag"] == "Fairuse"
    assert imgs["Alpha.jpg"]["redistributable"] == 0
    assert imgs["Alpha2.jpg"]["license_tag"] == "CC-BY-SA" and imgs["Alpha2.jpg"]["redistributable"] == 1
    assert imgs["Broken.jpg"]["license_tag"] == "unknown" and imgs["Broken.jpg"]["redistributable"] == 0
    # hashed CDN path rebuilt offline from the file name
    h = __import__("hashlib").md5(b"Alpha.jpg").hexdigest()
    assert imgs["Alpha.jpg"]["image_url"] == f"https://static.wikia.nocookie.net/aesthetics/images/{h[0]}/{h[:2]}/Alpha.jpg/revision/latest"


def test_image_url_matches_known_live_path():
    # verified against the live CDN (HTTP 200): see README "Image URLs"
    assert ingest.image_url("Floral shoppe.jpg") == \
        "https://static.wikia.nocookie.net/aesthetics/images/3/32/Floral_shoppe.jpg/revision/latest"
    assert ingest.image_url("Tropicália é.png").endswith("/revision/latest") and "%" in ingest.image_url("Tropicália é.png")


def test_fts_is_external_content_and_wal(fixture_db):
    c = sqlite3.connect(fixture_db[0])
    assert c.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
    assert c.execute("SELECT count(*) FROM chunks_fts WHERE chunks_fts MATCH 'tulle'").fetchone()[0] == 1


def test_infobox_survives_unbalanced_bold():
    art = ingest.parse_article("Glam", (
        "{{Aesthetic\n|title1=Glam\n|key_colours=Pink, gold\n"
        "|preceded_by=<big>'''[[A]]<br>'''[[B]]'''</big>}}\n"
        "'''Glam''' is shiny.\n\n==Visuals==\nRhinestones.\n"))
    assert art.infobox["key_colours"] == "Pink, gold"
    assert ("preceded_by", "B") in art.relations
    assert [name for name, _ in art.sections] == ["profile", "visuals"]


def test_image_url_uses_the_stored_capital_letter():
    assert ingest.image_url("mad_scientist.jpg") == ingest.image_url("Mad scientist.jpg")
    assert "/6/68/Mad_scientist.jpg/" in ingest.image_url("mad_scientist.jpg")


def test_one_file_in_two_spellings_is_listed_once(tmp_path):
    xml = tmp_path / "dump.xml"
    xml.write_text(
        '<mediawiki xmlns="http://www.mediawiki.org/xml/export-0.11/"><page><title>Glam</title><ns>0</ns>'
        "<revision><text>{{Aesthetic\n|image1=Ball gown.jpg}}\n&lt;gallery&gt;\nball_gown.jpg|Again\n"
        "&lt;/gallery&gt;</text></revision></page></mediawiki>", encoding="utf-8")
    ingest.build(xml, tmp_path / "a.db", verbose=False)
    c = sqlite3.connect(tmp_path / "a.db")
    assert c.execute("SELECT filename, is_hero FROM aesthetic_images").fetchall() == [("Ball gown.jpg", 1)]
