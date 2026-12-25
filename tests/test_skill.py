import re
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1] / "skills" / "aesthetics-director" / "SKILL.md"
TOOLS = ["search_aesthetics", "get_aesthetic_profile", "traverse_aesthetic_graph",
         "compare_aesthetics", "get_moodboard_images", "extract_color_palette"]


def frontmatter():
    m = re.match(r"---\n(.*?)\n---\n", SKILL.read_text(), re.S)
    assert m, "missing YAML frontmatter"
    return dict(line.split(": ", 1) for line in m.group(1).splitlines())


def test_frontmatter_is_valid_for_skill_upload():
    fm = frontmatter()
    assert re.fullmatch(r"[a-z0-9-]{1,64}", fm["name"]) and fm["name"] == SKILL.parent.name
    assert not re.search(r"claude|anthropic", fm["name"])
    assert 0 < len(fm["description"]) <= 1024
    assert not re.search(r"<[^>]+>", fm["description"])          # no XML-ish tags


def test_skill_only_references_real_tools_and_sections():
    import server
    body = SKILL.read_text()
    for t in TOOLS:
        assert t in body and callable(getattr(server, t))             # every tool is mentioned and exists
    for rel in re.findall(r'"(parent_genre|subgenre|preceded_by|succeeded_by|related|overlaps)"', body):
        assert rel in server.RELATIONS
    assert "CC BY-SA 3.0" in body


def test_linked_references_exist():
    for page in [SKILL, *SKILL.parent.glob("references/**/*.md")]:
        for link in re.findall(r"\]\(([^)#:]+)\)", page.read_text()):
            assert (page.parent / link).exists(), f"{page.name} -> {link}"


def test_look_tables_are_complete_and_unique():
    total = 0
    for page in SKILL.parent.glob("references/looks/*.md"):
        width, names = 0, []
        for line in page.read_text().splitlines():
            if not line.startswith("| "):
                width = 0
                continue
            cells = [c.strip() for c in line.strip("|").split("|")]
            if not width:
                width, header = len(cells), True
            elif set(cells[0]) == {"-"}:
                header = False
            else:
                assert len(cells) == width and all(cells) and not header, f"{page.name}: {line}"
                names.append(cells[0].lower())
        assert len(names) == len(set(names)), page.name
        total += len(names)
    assert total > 200
