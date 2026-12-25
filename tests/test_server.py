import httpx
import pytest

import server


@pytest.mark.parametrize("raw", ['', 'a-b', '"unbalanced', "it's (NEAR) AND OR *", "pink -hearts", "\\ ; DROP"])
def test_fts_query_never_breaks_match(conn, raw):
    server.search(conn, raw, semantic=False)     # must not raise


def test_fts_query_quotes_tokens():
    assert server.fts_query('pink-hearts "x"') == '"pink" OR "hearts" OR "x"'
    assert server.fts_query("   ") == ""


def test_search_finds_and_filters(conn):
    hits = server.search(conn, "pink hearts", semantic=False)
    assert hits[0]["slug"] == "alpha-core" and hits[0]["url"].endswith("Alpha_Core")
    assert [h["slug"] for h in server.search(conn, "aesthetic", decade="1980s", semantic=False)] == ["beta-wave"]
    assert all("pink" in " ".join(h["key_colours"]).lower() for h in server.search(conn, "aesthetic", color="pink", semantic=False))
    assert server.search(conn, "aesthetic", category="music", semantic=False)[0]["slug"] == "beta-wave"


def test_search_title_match_outranks_body(conn):
    assert server.search(conn, "Gamma Pop", semantic=False)[0]["slug"] == "gamma-pop"


def test_profile_sections_and_aliases(conn):
    p = server.profile(conn, "Alphacore", ["visual"])     # alias + section alias
    assert p["slug"] == "alpha-core" and list(p["sections"]) == ["visuals"]
    assert "tulle" in p["sections"]["visuals"]
    assert "fashion" in p["available_sections"] and "infobox" not in p["available_sections"]
    assert p["relations"]["subgenre"] == ["Gamma Pop"] and p["relations"]["related"] == ["Beta Wave", "Ghost Page"]
    assert "CC BY-SA" in p["attribution"]
    assert len(server.profile(conn, "alpha-core", ["visuals"], max_chars=10)["sections"]["visuals"]) < 40


def test_profile_unknown_slug_suggests(conn):
    with pytest.raises(ValueError, match="alpha-core"):
        server.profile(conn, "alpha")


def test_traverse_depth_relations_and_cycles(conn):
    d1 = {n["slug"] for n in server.traverse(conn, "alpha-core", max_depth=1)["nodes"]}
    assert d1 == {"beta-wave", "gamma-pop", "delta-loop"}
    # gamma-pop <-> delta-loop <-> alpha-core form a cycle: start node never reappears, no duplicates
    nodes = server.traverse(conn, "alpha-core", max_depth=3)["nodes"]
    slugs = [n["slug"] for n in nodes]
    assert "alpha-core" not in slugs and len(slugs) == len(set(slugs))
    sub = server.traverse(conn, "alpha-core", ["subgenre"])["nodes"]
    assert [(n["slug"], n["via"]) for n in sub] == [("gamma-pop", "subgenre")]
    up = server.traverse(conn, "gamma-pop", ["parent_genre"])["nodes"]
    assert [(n["slug"], n["via"]) for n in up] == [("alpha-core", "parent_genre")]
    # alpha-core -> beta-wave is declared "succeeded_by" on alpha, "preceded_by" on beta: lineage both ways
    lineage = server.traverse(conn, "alpha-core", ["succeeded_by"])["nodes"]
    assert [(n["slug"], n["via"]) for n in lineage] == [("beta-wave", "succeeded_by")]
    back = server.traverse(conn, "beta-wave", ["preceded_by"])["nodes"]
    assert [(n["slug"], n["via"]) for n in back] == [("alpha-core", "preceded_by")]


def test_traverse_validates_input(conn):
    with pytest.raises(ValueError):
        server.traverse(conn, "alpha-core", ["nonsense"])
    assert server.traverse(conn, "alpha-core", max_depth=99)["max_depth"] == 3


def test_compare(conn):
    c = server.compare(conn, "alpha-core", "beta-wave")
    assert [x.lower() for x in c["colours"]["shared"]] == ["pink"]
    assert "stars" in c["motifs"]["shared"] and "Joy" not in c["values"]["only_a"]
    assert {r["relation"] for r in c["direct_relations"]} >= {"related", "succeeded_by"}
    pairs = [(r["from"], r["relation"], r["to"]) for r in c["direct_relations"]]
    assert len(pairs) == len(set(pairs))
    assert c["shared_neighbours"] == []            # alpha<->beta share no third neighbour in the fixture


def test_moodboard_orders_hero_first_and_flags_licences(conn):
    m = server.moodboard(conn, "alpha-core", limit=8)
    assert m["images"][0]["is_hero"] is True and m["images"][0]["license"] == "Fairuse"
    assert m["images"][1]["redistributable"] is True      # free images before unknown ones
    assert len(server.moodboard(conn, "alpha-core", limit=1)["images"]) == 1


def test_scaled_url():
    u = "https://static.wikia.nocookie.net/aesthetics/images/3/32/X.jpg/revision/latest"
    assert server.scaled(u, 448) == u + "/scale-to-width-down/448"
    assert server.scaled(u, 99999).endswith("/scale-to-width-down/1024")
    assert server.scaled("https://other.example/x.jpg", 448) == "https://other.example/x.jpg"


def test_moodboard_exposes_scaled_thumbnail_url(conn):
    img = server.moodboard(conn, "alpha-core", width=300)["images"][0]
    assert img["thumb_url"] == img["url"] + "/scale-to-width-down/300"


def test_fts_query_drops_filler_words_but_never_everything():
    assert server.fts_query("Feen und Pilze with the moss") == '"Feen" OR "Pilze" OR "moss"'
    assert server.fts_query("the of") == '"the" OR "of"'


def test_moodboard_pictures_make_up_for_deleted_files(conn, monkeypatch):
    import io

    from PIL import Image

    everything = server.moodboard(conn, "alpha-core", limit=8)["images"]
    assert len(everything) >= 2
    dead = everything[0]["thumb_url"]

    def fake_load(url=None, local_path=None):
        if url == server.scaled(everything[0]["url"], 448):
            raise ValueError("404")
        buf = io.BytesIO()
        Image.new("RGB", (10, 10), "red").save(buf, "PNG")
        return Image.open(buf)

    monkeypatch.setattr(server, "load_image", fake_load)
    meta, pictures = server.moodboard_pictures(conn, "alpha-core", limit=1)
    assert len(pictures) == 1
    assert [i["included"] for i in meta["images"]] == [False, True]
    assert meta["images"][0]["thumb_url"] == dead


def test_search_by_filter_alone(conn):
    hits = server.search(conn, "", decade="2020s", semantic=False)
    assert {h["slug"] for h in hits} == {"gamma-pop", "delta-loop"}
    assert hits[0]["matched_by"] == ["filter"]
    assert server.search(conn, "", semantic=False) == []


def test_filter_reaches_matches_far_down_the_ranking(tmp_path):
    import ingest
    from conftest import NS, _page

    box = "{{Aesthetic\n|decade_of_origin=%s\n|key_colours=Red}}\n%s"
    pages = [_page(f"Neon {i}", box % ("2010s", "neon neon neon")) for i in range(250)]
    pages.append(_page("Old Sign", box % ("1950s", "A long text about diners and roads, once with neon. " + "word " * 100)))
    xml = tmp_path / "d.xml"
    xml.write_text(f'<mediawiki xmlns="{NS}">' + "".join(pages) + "</mediawiki>", encoding="utf-8")
    ingest.build(xml, tmp_path / "d.db", verbose=False)
    c = server.connect(tmp_path / "d.db")
    assert [h["slug"] for h in server.search(c, "neon", decade="1950s", semantic=False)] == ["old-sign"]
    c.close()


@pytest.mark.parametrize("typo, slug", [("Gama Popp", "gamma-pop"), ("alphacoer", "alpha-core")])
def test_misspelt_name_gets_a_suggestion(conn, typo, slug):
    with pytest.raises(ValueError, match=f"Did you mean: {slug}"):
        server.resolve(conn, typo)


def test_bot_check_is_reported_and_not_retried(conn, monkeypatch):
    calls = []

    def blocked(url):
        calls.append(url)
        req = httpx.Request("GET", url)
        resp = httpx.Response(403, headers={"cf-mitigated": "challenge"}, request=req)
        raise httpx.HTTPStatusError("403", request=req, response=resp)

    monkeypatch.setattr(server.netsafe, "fetch_bytes", blocked)
    slug = conn.execute("SELECT a.slug FROM aesthetics a JOIN aesthetic_images i ON i.aesthetic_id=a.id").fetchone()[0]
    result = server.palette_result(conn, slug, None, None, 5)
    assert result["palette"] == [] and "blocks automated" in result["error"]
    assert "declared_key_colours" in result and len(calls) == 1
    meta, pictures = server.moodboard_pictures(conn, slug, 1)
    assert not pictures and "blocks automated" in meta["images"][0]["error"]
