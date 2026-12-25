import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

NS = "http://www.mediawiki.org/xml/export-0.11/"


def _page(title, text, ns=0, redirect=None):
    r = f'<redirect title="{redirect}" />' if redirect else ""
    esc = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return (f"<page><title>{title}</title><ns>{ns}</ns><id>1</id>{r}"
            f"<revision><text>{esc}</text></revision></page>")


FIXTURE_PAGES = [
    _page("Alpha Core", """{{Aesthetic
|title1=Alpha Core
|image1=Alpha.jpg
|caption1=The hero
|other_names=Alphacore, A-Core
|decade_of_origin=2010s
|key_colours=Pink, white, Earthy tones (brown, moss green)
|key_motifs=Hearts, stars
|key_values=Nostalgia, joy
|related_aesthetics=[[Beta Wave]]<br>[[Ghost Page]]
|subgenres=[[Gamma Pop]]
|succeeded_by=[[Beta Wave]]}}
{{Needs work}}
'''Alpha Core''' is a pink aesthetic about hearts.<ref>junk</ref>

== Visuals ==
Pink hearts everywhere and tulle skirts.

== Fashion ==
Lace and ribbons.

== Gallery ==
<gallery>
Alpha2.jpg|Second image
[[File:Broken.jpg|thumb]]
</gallery>

== References ==
<references />
[[Category:Girly]]
[[Category:2010s]]"""),
    _page("Beta Wave", """{{Aesthetic
|decade_of_origin=1980s
|key_colours=Blue, pink
|key_motifs=Waves, stars
|key_values=Joy
|related_aesthetics=[[Alpha Core]]
|preceded_by=[[Alpha Core]]}}
'''Beta Wave''' is a blue aesthetic about synth waves and neon grids.

== History ==
Born in the 1980s on cassette tapes.
[[Category:Music]]"""),
    _page("Gamma Pop", """{{Aesthetic
|decade_of_origin=2020s
|key_colours=Green
|related_aesthetics=[[Alpha Core]]<br>[[Delta Loop]]}}
'''Gamma Pop''' is a green subgenre of Alpha Core."""),
    _page("Delta Loop", """{{Aesthetic
|decade_of_origin=2020s
|related_aesthetics=[[Gamma Pop]]<br>[[Alpha Core]]}}
'''Delta Loop''' closes a cycle of related aesthetics."""),
    _page("Alphacore", "#REDIRECT [[Alpha Core]]", redirect="Alpha Core"),
    _page("File:Alpha.jpg", "{{Fairuse}}\n[[Category:Images]]", ns=6),
    _page("File:Alpha2.jpg", "{{CC-BY-SA}}", ns=6),
    _page("Talk:Alpha Core", "ignore me", ns=1),
]
FIXTURE_XML = (f'<mediawiki xmlns="{NS}" version="0.11"><siteinfo><sitename>t</sitename></siteinfo>'
               + "".join(FIXTURE_PAGES) + "</mediawiki>")


@pytest.fixture(scope="session")
def fixture_db(tmp_path_factory):
    import ingest
    d = tmp_path_factory.mktemp("db")
    xml = d / "dump.xml"
    xml.write_text(FIXTURE_XML, encoding="utf-8")
    db = d / "aesthetics.db"
    stats = ingest.build(xml, db, embed=False, verbose=False)
    return db, stats


@pytest.fixture()
def conn(fixture_db):
    import server
    c = server.connect(fixture_db[0])
    yield c
    c.close()
