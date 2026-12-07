"""Tests for the monthly AME Guide update (ParsePDFChuckes/1_parser/update_guide.py)
and the PDF-keyed page-text cache in chunked_parser.source_pages().

Small hand-made PDFs and data folders only; the real 932-page guide is not used.
"""
import copy
import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PARSER_DIR = ROOT / "ParsePDFChuckes" / "1_parser"


def _load(name):
    sys.path.insert(0, str(PARSER_DIR))  # chunked_parser imports extract_ame_guide
    try:
        spec = importlib.util.spec_from_file_location(name, PARSER_DIR / f"{name}.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    finally:
        sys.path.remove(str(PARSER_DIR))


ug = _load("update_guide")


# --------------------------------------------------------------------------
# Tiny PDFs
# --------------------------------------------------------------------------
def make_pdf(path, lines, title=None):
    """Write a one-page PDF showing `lines` in Helvetica (valid xref, so any reader opens it)."""
    def esc(s):
        return s.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")

    text = "BT /F1 12 Tf 14 TL 72 720 Td " + " ".join(f"({esc(l)}) Tj T*" for l in lines) + " ET"
    objs = [
        "<< /Type /Catalog /Pages 2 0 R >>",
        "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
        "/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        f"<< /Length {len(text)} >>\nstream\n{text}\nendstream",
    ]
    if title:
        objs.append(f"<< /Title ({esc(title)}) >>")
    out, offsets = b"%PDF-1.4\n", []
    for i, body in enumerate(objs, 1):
        offsets.append(len(out))
        out += f"{i} 0 obj\n{body}\nendobj\n".encode("latin-1")
    xref = len(out)
    out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode()
    out += "".join(f"{o:010d} 00000 n \n" for o in offsets).encode()
    info = f" /Info {len(objs)} 0 R" if title else ""
    out += f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R{info} >>\nstartxref\n{xref}\n%%EOF\n".encode()
    Path(path).write_bytes(out)
    return Path(path)


def guide_pdf(path, version="11/25/2026"):
    return make_pdf(path, ["2026", "GUIDE FOR AVIATION MEDICAL EXAMINERS", f"(Updated {version})",
                           "Welcome to the Guide for Aviation Medical Examiners."])


# --------------------------------------------------------------------------
# PDF and version checks
# --------------------------------------------------------------------------
def test_reads_version_from_guide_pdf(tmp_path):
    assert ug.read_guide_version(guide_pdf(tmp_path / "g.pdf", "11/25/2026")) == "11/25/2026"


def test_reads_version_from_running_header(tmp_path):
    pdf = make_pdf(tmp_path / "g.pdf", ["Guide for Aviation Medical Examiners - Version 01/28/2027"])
    assert ug.read_guide_version(pdf) == "01/28/2027"


def test_title_in_metadata_is_enough(tmp_path):
    pdf = make_pdf(tmp_path / "g.pdf", ["(Updated 11/25/2026)"], title="FAA Guide for Aviation Medical Examiners")
    assert ug.read_guide_version(pdf) == "11/25/2026"


def test_rejects_file_that_is_not_a_pdf(tmp_path):
    f = tmp_path / "guide.pdf"
    f.write_text("GUIDE FOR AVIATION MEDICAL EXAMINERS (Updated 11/25/2026)")
    with pytest.raises(ug.GuideCheckError, match="not a PDF"):
        ug.read_guide_version(f)


def test_rejects_damaged_pdf(tmp_path):
    f = tmp_path / "guide.pdf"
    f.write_bytes(b"%PDF-1.4\nthis is not really a pdf")
    with pytest.raises(ug.GuideCheckError):
        ug.read_guide_version(f)


def test_rejects_other_pdf(tmp_path):
    pdf = make_pdf(tmp_path / "form.pdf", ["Application for Airman Medical Certificate", "Updated 11/25/2026"])
    with pytest.raises(ug.GuideCheckError, match="does not look like"):
        ug.read_guide_version(pdf)


def test_rejects_guide_without_version(tmp_path):
    pdf = make_pdf(tmp_path / "g.pdf", ["GUIDE FOR AVIATION MEDICAL EXAMINERS"])
    with pytest.raises(ug.GuideCheckError, match="version date"):
        ug.read_guide_version(pdf)


@pytest.mark.parametrize("new, current, allow_same, expected", [
    ("11/25/2026", "08/26/2026", False, True),
    ("08/26/2026", "08/26/2026", False, False),
    ("08/26/2026", "08/26/2026", True, True),
    ("07/29/2026", "08/26/2026", True, False),
    ("01/28/2027", "12/30/2026", False, True),   # compared as dates, not strings
    ("11/25/2026", None, False, True),
])
def test_is_newer(new, current, allow_same, expected):
    assert ug.is_newer(new, current, allow_same) is expected


def _repo_with_meta(tmp_path, version):
    web = tmp_path / "ParsePDFChuckes" / "2_website_data"
    web.mkdir(parents=True)
    (web / "meta.json").write_text(json.dumps({"guide_version": version}))
    return tmp_path


def test_main_stops_when_not_newer(tmp_path, monkeypatch):
    repo = _repo_with_meta(tmp_path / "repo", "08/26/2026")
    monkeypatch.setattr(ug, "REPO", str(repo))
    monkeypatch.setattr(ug.load_state, "__defaults__", (str(repo),))
    monkeypatch.setattr(ug, "run_pipeline", lambda *a: pytest.fail("pipeline must not run"))
    out = tmp_path / "gh_output"
    code = ug.main([str(guide_pdf(tmp_path / "old.pdf", "07/29/2026")), "--github-output", str(out)])
    assert code == ug.NOT_NEWER
    assert "status=not-newer" in out.read_text()


def test_main_rejects_non_guide(tmp_path, monkeypatch):
    repo = _repo_with_meta(tmp_path / "repo", "08/26/2026")
    monkeypatch.setattr(ug.load_state, "__defaults__", (str(repo),))
    monkeypatch.setattr(ug, "run_pipeline", lambda *a: pytest.fail("pipeline must not run"))
    pdf = make_pdf(tmp_path / "x.pdf", ["Something else", "Updated 12/30/2026"])
    assert ug.main([str(pdf)]) == ug.REJECTED


def test_main_check_only_accepts_newer(tmp_path, monkeypatch):
    repo = _repo_with_meta(tmp_path / "repo", "08/26/2026")
    monkeypatch.setattr(ug.load_state, "__defaults__", (str(repo),))
    monkeypatch.setattr(ug, "run_pipeline", lambda *a: pytest.fail("pipeline must not run"))
    assert ug.main([str(guide_pdf(tmp_path / "new.pdf")), "--check-only"]) == ug.OK


# --------------------------------------------------------------------------
# Page-text cache keyed on the PDF's hash (chunked_parser.source_pages)
# --------------------------------------------------------------------------
@pytest.fixture
def cp():
    pytest.importorskip("pdfplumber")
    return _load("chunked_parser")


def test_cache_reused_for_same_pdf(tmp_path, cp, monkeypatch):
    pdf = guide_pdf(tmp_path / "a.pdf", "08/26/2026")
    calls = []
    monkeypatch.setattr(cp, "_read_pages", lambda p: calls.append(p) or [f"text of {Path(p).name}"])
    assert cp.source_pages(str(pdf), str(tmp_path / "out")) == ["text of a.pdf"]
    assert cp.source_pages(str(pdf), str(tmp_path / "out")) == ["text of a.pdf"]
    assert len(calls) == 1


def test_cache_rebuilt_for_new_pdf_in_same_folder(tmp_path, cp, monkeypatch):
    old, new = guide_pdf(tmp_path / "old.pdf", "08/26/2026"), guide_pdf(tmp_path / "new.pdf", "11/25/2026")
    monkeypatch.setattr(cp, "_read_pages", lambda p: [f"text of {Path(p).name}"])
    out = str(tmp_path / "out")
    assert cp.source_pages(str(old), out) == ["text of old.pdf"]
    assert cp.source_pages(str(new), out) == ["text of new.pdf"]
    cached = json.loads((tmp_path / "out" / "_source_pages.json").read_text())
    assert cached["pdf_sha256"] == cp.pdf_sha256(str(new))


def test_cache_keyed_on_content_not_name(tmp_path, cp, monkeypatch):
    """Replacing ame_guide.pdf in place (same path) must still invalidate the cache."""
    pdf, out = tmp_path / "ame_guide.pdf", str(tmp_path / "out")
    monkeypatch.setattr(cp, "_read_pages", lambda p: [Path(p).read_bytes().decode("latin-1")])
    guide_pdf(pdf, "08/26/2026")
    first = cp.source_pages(str(pdf), out)
    guide_pdf(pdf, "11/25/2026")
    assert cp.source_pages(str(pdf), out) != first


def test_old_unkeyed_cache_is_ignored(tmp_path, cp, monkeypatch):
    out = tmp_path / "out"
    out.mkdir()
    (out / "_source_pages.json").write_text(json.dumps(["stale text from the previous guide"]))
    monkeypatch.setattr(cp, "_read_pages", lambda p: ["fresh"])
    assert cp.source_pages(str(guide_pdf(tmp_path / "g.pdf")), str(out)) == ["fresh"]


def test_reads_real_page_text(tmp_path, cp):
    pages = cp.source_pages(str(guide_pdf(tmp_path / "g.pdf", "11/25/2026")), str(tmp_path / "out"))
    assert len([p for p in pages if p.strip()]) == 1
    assert "Updated 11/25/2026" in pages[0]


# --------------------------------------------------------------------------
# Change report
# --------------------------------------------------------------------------
def row(cond, decisions, disposition=None, label=None):
    return {"label": label, "condition": cond, "decisions": decisions,
            "disposition": disposition or " ".join(d.upper() for d in decisions)}


def cond(cid, name, rows, decisions=None):
    return {"id": cid, "name": name, "name_in_guide": name.upper(), "rows": rows,
            "decisions": decisions or sorted({d for r in rows for d in r["decisions"]})}


def state(conditions, matched, added, site_only=(), low=(), version="08/26/2026", issues=(),
          placed=None, total=None, dispositions=None):
    conds = {c["id"]: c for c in conditions}
    n_rows = sum(len(c["rows"]) for c in conditions)
    return {
        "meta": {"guide_version": version,
                 "counts": {"conditions": len(conds), "categories": 3, "disposition_rows": n_rows,
                            "reference_pages": 10},
                 "validation": {"disposition_rows_in_guide": total if total is not None else n_rows,
                                "disposition_rows_placed": placed if placed is not None else n_rows,
                                "rows_without_recognised_decision": 0, "issues": list(issues)}},
        "conditions": conds,
        "map": {"counts": {"siteConditionsAfter": len(matched) + len(added) + len(site_only),
                           "matchedLowConfidence": len(low)},
                "matched": [{"siteId": s, "siteName": s.title(), "parsedId": p} for s, p in matched],
                "added": [{"id": p, "parsedId": p, "name": p.title()} for p in added],
                "siteOnly": [{"siteId": s, "siteName": s.title()} for s in site_only],
                "lowConfidence": [{"siteId": s, "parsedId": p, "method": "token-subset", "confidence": 0.7}
                                  for s, p in low],
                "oneGuideDuplicatesLeftAsIs": []},
        "data": {"conditions": [{"id": s, "parsedId": p, "fields": {"disposition": (dispositions or {}).get(s, "issue")}}
                                for s, p in list(matched) + [(a, a) for a in added]]},
        "report": "# Site update report\n\n## Counts\n\n| | Count |\n|---|---|\n| Site conditions after | 3 |\n\n"
                  "## Row handling\n\nnot included\n",
    }


ASTHMA = cond("asthma", "Asthma", [row("Mild, seasonal", ["issue"]), row("Severe", ["defer"])])
GOUT = cond("gout", "Gout", [row("Gout", ["issue"])])
STROKE = cond("stroke", "Stroke (CVA) or TIA", [row("CVA", ["defer"]), row("TIA", ["defer"])])


def before_state():
    return state([ASTHMA, GOUT, STROKE], matched=[("asthma", "asthma"), ("cva-or-tia", "stroke")], added=["gout"])


def test_identical_data_reports_no_changes():
    b = before_state()
    d = ug.diff_states(b, copy.deepcopy(b), new_version="08/26/2026")
    assert not d["changed"] and not d["problems"]
    text = ug.render_summary(d, b, b)
    assert "**No changes**" in text and "Nothing needs special attention." in text
    assert "### Counts" in text and "Row handling" not in text


def test_added_removed_and_renamed_conditions():
    b = before_state()
    renamed = cond("cerebrovascular-accident", "Cerebrovascular Accident (Stroke) or TIA",
                   [row("CVA", ["defer"]), row("TIA", ["defer"])])
    new = cond("alpha-gal", "Alpha-gal Syndrome", [row("Alpha-gal", ["issue"])])
    a = state([ASTHMA, renamed, new], matched=[("asthma", "asthma"), ("cva-or-tia", "cerebrovascular-accident")],
              added=["alpha-gal"], version="11/25/2026")
    d = ug.diff_states(b, a, new_version="11/25/2026")
    assert d["renamed"] == [("stroke", "cerebrovascular-accident", 1.0)]
    assert d["removed"] == ["gout"] and d["added"] == ["alpha-gal"]
    # gout was a parsed-only ("added") page, so its URL disappears
    assert d["site_ids_removed"] == [("gout", "Gout")]
    assert d["match_moved"] == [("cva-or-tia", "Cva-Or-Tia", "stroke", "cerebrovascular-accident")]
    text = ug.render_summary(d, b, a)
    assert "condition page(s) removed" in text and "`gout`" in text
    assert "Likely renamed" in text and "`stroke`" in text and "`cerebrovascular-accident`" in text
    assert "[!WARNING]" in text


def test_dropped_heading_leaves_stale_site_page_flagged():
    b = before_state()
    a = state([ASTHMA, GOUT], matched=[("asthma", "asthma")], added=["gout"], site_only=["cva-or-tia"])
    d = ug.diff_states(b, a)
    assert d["now_site_only"] == [("cva-or-tia", "Cva-Or-Tia", "stroke")]
    assert d["site_ids_removed"] == []   # page kept, but with the old guide's content
    assert "removed from the FAA guide" in ug.render_summary(d, b, a)


def test_decision_changes():
    b = before_state()
    asthma2 = cond("asthma", "Asthma", [row("Mild, seasonal", ["issue"]), row("Severe", ["deny"]),
                                         row("Exercise-induced", ["caci"])])
    gout2 = cond("gout", "Gout", [row("Gout", ["issue"], disposition="ISSUE if no attacks in 12 months")])
    a = state([asthma2, gout2, STROKE], matched=[("asthma", "asthma"), ("cva-or-tia", "stroke")],
              added=["gout"], dispositions={"asthma": "deny"})
    d = ug.diff_states(b, a)
    ch = d["decision_changes"]
    assert set(ch) == {"asthma", "gout"}
    assert ch["asthma"]["decisions"] == (["defer", "issue"], ["caci", "deny", "issue"])
    assert ch["asthma"]["rows_decisions_changed"] == [("Severe", ["defer"], ["deny"])]
    assert ch["asthma"]["rows_added"] == [("Exercise-induced", ["caci"])]
    assert ch["gout"] == {"rows_reworded": ["Gout"]}
    assert d["site_disposition_changed"] == [("asthma", "issue", "deny")]
    text = ug.render_summary(d, b, a)
    assert "Row decisions changed: Severe: defer → deny" in text
    assert "`asthma`: issue → deny" in text


def test_punctuation_and_spacing_are_not_changes():
    old = cond("blood", "Blood", [row("Disease of the blood-forming tissues * IRBBB", ["defer"],
                                      disposition="Requires FAA decision - submit records")])
    new = cond("blood", "Blood", [row("Disease of the blood- forming  tissues *IRBBB", ["defer"],
                                      disposition="Requires FAA decision • submit records.")])
    assert ug.decision_changes(old, new) == {}


def test_new_low_confidence_match_reported():
    b = before_state()
    a = state([ASTHMA, GOUT, STROKE], matched=[("asthma", "asthma"), ("cva-or-tia", "stroke")],
              added=["gout"], low=[("cva-or-tia", "stroke")])
    d = ug.diff_states(b, a)
    assert [m["siteId"] for m in d["new_low_confidence"]] == ["cva-or-tia"]


@pytest.mark.parametrize("kwargs, expected", [
    ({"placed": 4, "total": 5}, "Only 4 of 5 disposition rows"),
    ({"issues": ["duplicate ids: ['gout']"]}, "Validation issue: duplicate ids"),
    ({"version": None}, "no version date"),
])
def test_broken_parse_is_a_problem(kwargs, expected):
    b = before_state()
    a = state([ASTHMA, GOUT, STROKE], matched=[("asthma", "asthma"), ("cva-or-tia", "stroke")],
              added=["gout"], **kwargs)
    d = ug.diff_states(b, a)
    assert any(expected in p for p in d["problems"]), d["problems"]
    assert "Do not merge" in ug.render_summary(d, b, a)


def test_far_fewer_conditions_or_rows_is_a_problem():
    many = [cond(f"c{i}", f"Condition {i}", [row(f"r{i}a", ["issue"]), row(f"r{i}b", ["defer"])]) for i in range(20)]
    b = state(many, matched=[], added=[c["id"] for c in many])
    a = state(many[:17], matched=[], added=[c["id"] for c in many[:17]])      # 15% fewer
    problems = ug.diff_states(b, a)["problems"]
    assert any("Far fewer conditions" in p for p in problems)
    assert any("Far fewer disposition rows" in p for p in problems)
    assert ug.diff_states(b, a, max_drop=0.2)["problems"] == []


def test_version_mismatch_between_pdf_and_parse_is_a_problem():
    b = before_state()
    d = ug.diff_states(b, copy.deepcopy(b), new_version="11/25/2026")
    assert any("first page says 11/25/2026" in p for p in d["problems"])


def test_pr_body_is_cut_at_a_section():
    summary = "# Title\n\n## A\n\n" + "x" * 100 + "\n\n## B\n\n" + "y" * 400 + "\n"
    body = ug.pr_body(summary, limit=260)
    assert len(body) <= 260 and "## A" in body and "## B" not in body
    assert "guide_update_summary.md" in body
    assert ug.pr_body(summary) == summary


# --------------------------------------------------------------------------
# Signs of a parser error (draft PR)
# --------------------------------------------------------------------------
@pytest.mark.parametrize("heading, flagged", [
    ("or cataract surgery with Lens Implant.)", True),
    ("And Other MOTOR NEURON DISEASES", True),
    ("(Use for VISION surgery such as Lens Implantation", True),
    ("- Two (2) or more episodes", True),
    ("cataract surgery", True),
    ("LENS IMPLANT", False),
    ("Orthostatic Hypotension", False),           # starts with "Or" but not the word "or"
    ("Anderson-Fabry Disease", False),
    ("ALPHA-GAL SYNDROME (meat allergy)", False),
])
def test_bad_heading(heading, flagged):
    assert bool(ug.bad_heading(heading)) is flagged


def test_new_fragment_heading_is_a_problem():
    b = before_state()
    frag = dict(cond("or-cataract-surgery-with-lens-implant", "x", [row("Surgery", ["issue"])]),
                name_in_guide="or cataract surgery with Lens Implant.)")
    a = state([ASTHMA, GOUT, STROKE, frag], matched=[("asthma", "asthma"), ("cva-or-tia", "stroke")],
              added=["gout", frag["id"]])
    problems = ug.diff_states(b, a)["problems"]
    assert any("Heading looks broken (starts with 'or')" in p and frag["id"] in p for p in problems)


def test_existing_odd_heading_is_not_flagged_again():
    odd = dict(cond("and-x", "x", [row("X", ["issue"])]), name_in_guide="and X")
    b = state([odd], matched=[], added=["and-x"])
    assert ug.diff_states(b, copy.deepcopy(b))["problems"] == []


def test_row_count_jump_is_a_problem():
    """Bell's Palsy in the 11/18/2026 guide: 4 rows split into 7 line fragments."""
    old = cond("bells-palsy", "Bell's Palsy", [row(f"{x} Single episode", ["issue"]) for x in "ABC"]
               + [row("Any additional neurological condition", ["defer"])])
    new = cond("bells-palsy", "Bell's Palsy", [row(f"fragment {i}", ["issue"]) for i in range(7)])
    problems = ug.diff_states(state([old], matched=[], added=["bells-palsy"]),
                              state([new], matched=[], added=["bells-palsy"]))["problems"]
    assert any("Row count of `bells-palsy` changed by more than 50%: 4 → 7" in p for p in problems)


@pytest.mark.parametrize("old_n, new_n, flagged", [(4, 7, True), (4, 1, True), (4, 6, False), (1, 2, False),
                                                    (2, 4, True), (6, 9, False)])
def test_row_count_threshold(old_n, new_n, flagged):
    old = cond("c", "C", [row(f"r{i}", ["issue"]) for i in range(old_n)])
    new = cond("c", "C", [row(f"r{i}", ["issue"]) for i in range(new_n)])
    problems = ug.parse_quality_problems({"c": old}, {"c": new}, [("c", "c")])
    assert any("Row count" in p for p in problems) is flagged


def test_new_undecided_row_is_a_problem():
    old = cond("c", "C", [row("A", ["issue"]), row("B", ["defer"])])
    new = cond("c", "C", [row("A Single episode", []), row("A", ["issue"]), row("B", ["defer"])])
    problems = ug.parse_quality_problems({"c": old}, {"c": new}, [("c", "c")])
    assert any("1 new row(s) with no recognised decision" in p and "A Single episode" in p for p in problems)


def test_undecided_rows_already_there_are_not_a_problem():
    old = cond("c", "C", [row("A", ["issue"]), row("Note", [])])
    new = cond("c", "C", [row("A", ["issue"]), row("Note", []), row("Other note", [])])
    assert not any("no recognised decision" in p
                   for p in ug.parse_quality_problems({"c": old}, {"c": new}, [("c", "c")]))


def test_quality_checks_follow_renames():
    b = before_state()
    renamed = cond("stroke-cva-tia", "Stroke (CVA) or TIA",
                   [row("CVA", ["defer"]), row("TIA", ["defer"]), row("CVA continued", [])])
    a = state([ASTHMA, GOUT, renamed], matched=[("asthma", "asthma"), ("cva-or-tia", "stroke-cva-tia")],
              added=["gout"])
    d = ug.diff_states(b, a)
    assert d["renamed"] and any("`stroke-cva-tia` has 1 new row(s)" in p for p in d["problems"])


# --------------------------------------------------------------------------
# removed_conditions.json (site shows a removal notice)
# --------------------------------------------------------------------------
def test_removed_pages_are_recorded_and_forgotten(tmp_path):
    path = tmp_path / "removed_conditions.json"
    b = before_state()
    a = state([ASTHMA, GOUT], matched=[("asthma", "asthma")], added=["gout"], site_only=["cva-or-tia"],
              version="11/18/2026")
    ug.update_removed(str(path), ug.diff_states(b, a), a, "08/26/2026", "11/18/2026")
    data = json.loads(path.read_text())
    assert data["conditions"] == {"cva-or-tia": {"name": "Cva-Or-Tia", "guideHeadingId": "stroke",
                                                 "lastInGuide": "08/26/2026", "removedInGuide": "11/18/2026"}}
    # next month: still gone -> entry kept unchanged
    ug.update_removed(str(path), ug.diff_states(a, copy.deepcopy(a)), a, "11/18/2026", "12/30/2026")
    assert json.loads(path.read_text())["conditions"]["cva-or-tia"]["removedInGuide"] == "11/18/2026"
    # heading comes back -> entry removed
    ug.update_removed(str(path), ug.diff_states(a, b), b, "12/30/2026", "01/27/2027")
    assert json.loads(path.read_text())["conditions"] == {}
