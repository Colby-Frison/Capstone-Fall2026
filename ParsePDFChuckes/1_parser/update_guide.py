#!/usr/bin/env python3
"""
Monthly FAA AME Guide update: check a new guide PDF, run the full pipeline
(run_all.sh) in a fresh output folder, replace 1_parser/ame_guide.pdf and write
a change summary for the person reviewing the pull request.

    python update_guide.py new_guide.pdf                      # check, parse, publish, summarise
    python update_guide.py new_guide.pdf --check-only         # only the PDF / version checks
    python update_guide.py ame_guide.pdf --allow-same-version # re-run the current guide (expect "no changes")

Used by `python src/scripts/capstone.py update-guide` and by
.github/workflows/update-ame-guide.yml. See Documentation/Updating_the_AME_Guide.md.

Checks before parsing
    - the file starts with %PDF- and opens as a PDF
    - the first pages contain "Guide for Aviation Medical Examiners"
    - its "Updated MM/DD/YYYY" date is newer than meta.json's guide_version

Change summary (6_docs/guide_update_summary.md)
    Compares the data before and after the run: conditions added / removed /
    likely renamed, decision changes, new low-confidence matches and site
    condition ids that disappeared (those break ?condition=<id> links).
    Condition ids are never remapped here - a renamed FAA heading is reported
    (redirects for old links go in src/data/guidance/condition_redirects.json).
    Site pages whose guide heading disappeared are recorded in
    src/data/guidance/removed_conditions.json; the site shows a removal notice.

The parse counts as broken (exit 1, draft PR) on validation issues, unplaced
disposition rows, a large drop in conditions or rows, and on signs of a parser
error: a new heading that starts lowercase, with "or"/"and" or punctuation; a
condition whose row count changes by more than 50% (and by 2+ rows); new rows
without a recognised decision in a condition that had none before.

Exit codes
    0  updated, parse looks healthy
    1  updated, but the parse looks broken (see "Needs attention" in the summary)
    2  file rejected: not a PDF, not the AME Guide, or no version date found
    3  not newer than the guide already on the site (nothing done)
    4  the pipeline itself failed (nothing to review)
"""
import argparse
import datetime
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from collections import OrderedDict

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
CURRENT_PDF = os.path.join(HERE, "ame_guide.pdf")
SUMMARY = os.path.join(REPO, "ParsePDFChuckes", "6_docs", "guide_update_summary.md")
REMOVED = os.path.join(REPO, "src", "data", "guidance", "removed_conditions.json")
FAA_PDF_URL = "https://www.faa.gov/ame_guide/media/ame_guide.pdf"

TITLE = "GUIDE FOR AVIATION MEDICAL EXAMINERS"
VERSION_RE = re.compile(r"(?:Updated|Version)\s*:?\s*(\d{1,2}/\d{1,2}/\d{4})", re.I)
MAX_DROP = 0.10          # fail when conditions or disposition rows fall by more than this
MAX_ROW_CHANGE = 0.5     # fail when one condition's row count changes by more than this...
MIN_ROW_CHANGE = 2       # ...and by at least this many rows (1 -> 2 rows is +100% but normal)
LIST_LIMIT = 40          # items shown per list in the summary
PR_BODY_LIMIT = 60000    # GitHub refuses PR bodies over 65536 characters

OK, BROKEN, REJECTED, NOT_NEWER, PIPELINE_FAILED = 0, 1, 2, 3, 4


class GuideCheckError(Exception):
    """The file is not a usable AME Guide PDF (message is shown to the uploader)."""


# ==========================================================================
# 1. Checks before parsing
# ==========================================================================
def parse_date(version):
    return datetime.datetime.strptime(version, "%m/%d/%Y").date()


def read_guide_version(pdf_path, pages=3):
    """Return the guide's version date ("MM/DD/YYYY") or raise GuideCheckError."""
    name = os.path.basename(pdf_path)
    if not os.path.isfile(pdf_path):
        raise GuideCheckError(f"{name}: file not found")
    with open(pdf_path, "rb") as f:
        if not f.read(5) == b"%PDF-":
            raise GuideCheckError(f"{name} is not a PDF file")
    import pypdf
    try:
        reader = pypdf.PdfReader(pdf_path)
        title = (reader.metadata.title if reader.metadata else None) or ""
        text = "\n".join(reader.pages[i].extract_text() or "" for i in range(min(pages, len(reader.pages))))
    except Exception as e:                     # pypdf raises many types for damaged files
        raise GuideCheckError(f"{name} could not be opened as a PDF ({e.__class__.__name__}: {e})")
    flat = re.sub(r"\s+", " ", f"{title}\n{text}").upper()
    if TITLE not in flat:
        raise GuideCheckError(f"{name} does not look like the FAA Guide for Aviation Medical Examiners "
                              f"(the title text was not found on its first {pages} pages)")
    m = VERSION_RE.search(text)
    if not m:
        raise GuideCheckError(f"{name}: no 'Updated MM/DD/YYYY' version date found on its first {pages} pages")
    try:
        parse_date(m.group(1))
    except ValueError:
        raise GuideCheckError(f"{name}: version date {m.group(1)!r} is not a valid date")
    return m.group(1)


def is_newer(new_version, current_version, allow_same=False):
    if not current_version:
        return True
    new, cur = parse_date(new_version), parse_date(current_version)
    return new > cur or (allow_same and new == cur)


# ==========================================================================
# 2. Snapshot of the published data (before / after the run)
# ==========================================================================
def _read_json(path, default):
    if not os.path.exists(path):
        return default
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def load_state(repo=REPO):
    web = os.path.join(repo, "ParsePDFChuckes", "2_website_data")
    guidance = os.path.join(repo, "src", "data", "guidance")
    conditions = {}
    for fn in sorted(glob.glob(os.path.join(web, "conditions", "*.json"))):
        c = _read_json(fn, None)
        conditions[c["id"]] = c
    report = os.path.join(repo, "ParsePDFChuckes", "6_docs", "site_update_report.md")
    return {
        "meta": _read_json(os.path.join(web, "meta.json"), {}),
        "conditions": conditions,
        "map": _read_json(os.path.join(guidance, "parsed_condition_map.json"), {}),
        "data": _read_json(os.path.join(guidance, "parsed_conditions.json"), {}),
        "report": open(report, encoding="utf-8").read() if os.path.exists(report) else "",
    }


# ==========================================================================
# 3. Comparing before / after
# ==========================================================================
def _norm(s):
    return re.sub(r"\s+", " ", (s or "")).strip().lower()


def _tokens(s):
    return set(re.findall(r"[a-z0-9]+", (s or "").lower()))


def _jaccard(a, b):
    return len(a & b) / len(a | b) if a and b else 0.0


def site_conditions(mp):
    """{site id: name} for every condition the site shows (see parsed_condition_map.json)."""
    out = {}
    for m in mp.get("matched", []):
        out[m["siteId"]] = m.get("siteName") or m["siteId"]
    for m in mp.get("siteOnly", []) + mp.get("oneGuideDuplicatesLeftAsIs", []):
        out[m["siteId"]] = m.get("siteName") or m["siteId"]
    for m in mp.get("added", []):
        out[m["id"]] = m.get("name") or m["id"]
    return out


def _words(s):
    """Words only: "blood- forming" / "blood-forming" and "•" / "-" bullets compare equal."""
    return " ".join(re.findall(r"[a-z0-9]+", (s or "").lower()))


def _rows_by_key(cond):
    """Rows keyed by the words of label + condition text (a repeated key gets a #n suffix)."""
    out, seen = OrderedDict(), {}
    for r in cond.get("rows", []):
        k = f"{_words(r.get('label'))}|{_words(r.get('condition'))}"
        seen[k] = seen.get(k, 0) + 1
        out[k if seen[k] == 1 else f"{k}#{seen[k]}"] = r
    return out


def _row_name(r):
    text = re.sub(r"\s+", " ", r.get("condition") or "").strip()
    label = (r.get("label") or "").strip()
    name = f"{label} {text}".strip() if label and not text.startswith(label) else text
    return (name[:90] + "…") if len(name) > 90 else (name or "(row without condition text)")


def rename_candidates(removed, added, threshold=0.5):
    """Pair removed and added conditions that look like the same FAA heading under a
    new name (similar name, or mostly the same disposition rows). Reported only."""
    scores = []
    for r_id, r in removed.items():
        r_rows = {_norm(x.get("condition")) for x in r.get("rows", [])}
        for a_id, a in added.items():
            a_rows = {_norm(x.get("condition")) for x in a.get("rows", [])}
            score = max(_jaccard(_tokens(r.get("name")), _tokens(a.get("name"))), _jaccard(r_rows, a_rows))
            if score >= threshold:
                scores.append((score, r_id, a_id))
    pairs, used = [], set()
    for score, r_id, a_id in sorted(scores, reverse=True):
        if r_id not in used and a_id not in used:
            used.update((r_id, a_id))
            pairs.append((r_id, a_id, round(score, 2)))
    return sorted(pairs)


def decision_changes(old, new):
    """What changed in one condition's decisions / disposition rows (empty dict = nothing)."""
    ch = OrderedDict()
    if sorted(old.get("decisions", [])) != sorted(new.get("decisions", [])):
        ch["decisions"] = (old.get("decisions", []), new.get("decisions", []))
    a, b = _rows_by_key(old), _rows_by_key(new)
    if [k for k in b if k not in a]:
        ch["rows_added"] = [(_row_name(b[k]), b[k].get("decisions", [])) for k in b if k not in a]
    if [k for k in a if k not in b]:
        ch["rows_removed"] = [(_row_name(a[k]), a[k].get("decisions", [])) for k in a if k not in b]
    changed, reworded = [], []
    for k in a:
        if k in b:
            if sorted(a[k].get("decisions", [])) != sorted(b[k].get("decisions", [])):
                changed.append((_row_name(a[k]), a[k].get("decisions", []), b[k].get("decisions", [])))
            elif _words(a[k].get("disposition")) != _words(b[k].get("disposition")):
                reworded.append(_row_name(a[k]))
    if changed:
        ch["rows_decisions_changed"] = changed
    if reworded:
        ch["rows_reworded"] = reworded
    return ch


def bad_heading(name):
    """Why a parsed condition heading looks like a fragment of a longer heading (or None).
    E.g. "or cataract surgery with Lens Implant.)" from a heading split over bookmarks."""
    n = (name or "").strip()
    if not n:
        return "empty heading"
    if not n[0].isalnum():
        return f"starts with {n[0]!r}"
    m = re.match(r"(or|and)\b", n, re.I)
    if m:
        return f"starts with {m.group(1)!r}"
    if n[0].islower():
        return "starts with a lowercase letter"
    return None


def parse_quality_problems(bc, ac, pairs):
    """Signs of a parser error rather than an FAA change. pairs: (old id, new id) of
    conditions present before and after (same id, or a likely rename)."""
    problems = []
    for k, c in ac.items():
        old = bc.get(k)
        heading = c.get("name_in_guide") or c.get("name")
        if old and _norm(old.get("name_in_guide") or old.get("name")) == _norm(heading):
            continue                              # unchanged heading: not new in this guide
        why = bad_heading(heading)
        if why:
            problems.append(f"Heading looks broken ({why}): `{k}` \"{heading}\"")
    for o, n in pairs:
        old_rows, new_rows = bc[o].get("rows", []), ac[n].get("rows", [])
        diff = len(new_rows) - len(old_rows)
        if old_rows and abs(diff) >= MIN_ROW_CHANGE and abs(diff) / len(old_rows) > MAX_ROW_CHANGE:
            problems.append(f"Row count of `{n}` changed by more than {round(MAX_ROW_CHANGE * 100)}%: "
                            f"{len(old_rows)} → {len(new_rows)} rows")
        if all(r.get("decisions") for r in old_rows):
            undecided = [_row_name(r) for r in new_rows if not r.get("decisions")]
            if undecided:
                problems.append(f"`{n}` has {len(undecided)} new row(s) with no recognised decision "
                                f"(it had none before): " + "; ".join(undecided[:3]))
    return problems


def diff_states(before, after, new_version=None, max_drop=MAX_DROP):
    d = OrderedDict()
    bm, am = before["meta"], after["meta"]
    bc, ac = before["conditions"], after["conditions"]

    # ---- does the parse look broken? ---------------------------------------
    problems = []
    av = am.get("validation", {})
    problems += [f"Validation issue: {i}" for i in av.get("issues", [])]
    if av.get("disposition_rows_placed") != av.get("disposition_rows_in_guide"):
        problems.append(f"Only {av.get('disposition_rows_placed')} of {av.get('disposition_rows_in_guide')} "
                        f"disposition rows in the guide were placed in a condition")
    if not am.get("guide_version"):
        problems.append("The parsed guide has no version date (meta.json guide_version is empty)")
    elif new_version and am["guide_version"] != new_version:
        problems.append(f"The parsed guide says version {am['guide_version']} but the PDF's first page "
                        f"says {new_version}")
    for key, label in (("conditions", "conditions"), ("disposition_rows", "disposition rows")):
        old_n = bm.get("counts", {}).get(key) or 0
        new_n = am.get("counts", {}).get(key) or 0
        if old_n and new_n < old_n * (1 - max_drop):
            problems.append(f"Far fewer {label} than before: {old_n} → {new_n} "
                            f"(more than {round(max_drop * 100)}% fewer)")
    d["problems"] = problems

    # ---- parsed conditions (2_website_data) --------------------------------
    removed = {k: bc[k] for k in bc if k not in ac}
    added = {k: ac[k] for k in ac if k not in bc}
    d["renamed"] = rename_candidates(removed, added)
    paired_old = {r for r, a, s in d["renamed"]}
    paired_new = {a for r, a, s in d["renamed"]}
    d["removed"] = sorted(k for k in removed if k not in paired_old)
    d["added"] = sorted(k for k in added if k not in paired_new)
    d["name_changed"] = sorted((k, bc[k].get("name_in_guide") or bc[k].get("name"),
                                ac[k].get("name_in_guide") or ac[k].get("name"))
                               for k in bc if k in ac and _norm(bc[k].get("name_in_guide") or bc[k].get("name"))
                               != _norm(ac[k].get("name_in_guide") or ac[k].get("name")))
    d["decision_changes"] = OrderedDict((k, ch) for k in sorted(bc) if k in ac
                                        for ch in [decision_changes(bc[k], ac[k])] if ch)
    pairs = [(k, k) for k in sorted(bc) if k in ac] + [(r, a) for r, a, _ in d["renamed"]]
    d["problems"] += parse_quality_problems(bc, ac, pairs)

    # ---- what the website shows (?condition=<site id>) ---------------------
    b_site, a_site = site_conditions(before["map"]), site_conditions(after["map"])
    d["site_ids_removed"] = sorted((k, b_site[k]) for k in b_site if k not in a_site)
    d["site_ids_added"] = sorted((k, a_site[k]) for k in a_site if k not in b_site)
    b_match = {m["siteId"]: m for m in before["map"].get("matched", [])}
    a_match = {m["siteId"]: m for m in after["map"].get("matched", [])}
    a_only = {m["siteId"] for m in after["map"].get("siteOnly", [])}
    d["now_site_only"] = sorted((k, b_site[k], b_match[k]["parsedId"]) for k in b_match if k in a_only)
    d["match_moved"] = sorted((k, b_site.get(k, k), b_match[k]["parsedId"], a_match[k]["parsedId"])
                              for k in b_match if k in a_match
                              and b_match[k]["parsedId"] != a_match[k]["parsedId"])
    b_low = {(m["siteId"], m["parsedId"]) for m in before["map"].get("lowConfidence", [])}
    d["new_low_confidence"] = [m for m in after["map"].get("lowConfidence", [])
                               if (m["siteId"], m["parsedId"]) not in b_low]
    b_disp = {c["id"]: c.get("fields", {}).get("disposition") for c in before["data"].get("conditions", [])}
    d["site_disposition_changed"] = sorted(
        (c["id"], b_disp[c["id"]], c.get("fields", {}).get("disposition"))
        for c in after["data"].get("conditions", [])
        if c["id"] in b_disp and b_disp[c["id"]] != c.get("fields", {}).get("disposition"))

    d["changed"] = any(d[k] for k in ("renamed", "removed", "added", "name_changed", "decision_changes",
                                      "site_ids_removed", "site_ids_added", "now_site_only", "match_moved",
                                      "new_low_confidence", "site_disposition_changed"))
    return d


# ==========================================================================
# 4. Summary (pull request body)
# ==========================================================================
def _limited(lines, limit=LIST_LIMIT):
    return lines if len(lines) <= limit else lines[:limit] + [f"- …and {len(lines) - limit} more"]


def _dec(decisions):
    return ", ".join(decisions) if decisions else "(none recognised)"


def report_sections(report, headings):
    """The '## <heading>' sections of site_update_report.md whose heading starts with one of headings."""
    out, keep = [], False
    for line in report.splitlines():
        if line.startswith("## "):
            keep = any(line[3:].startswith(h) for h in headings)
        if keep:
            out.append(line)
    return "\n".join(out).strip()


def render_summary(d, before, after, pdf_name=None):
    bm, am = before["meta"], after["meta"]
    bc, ac = before["conditions"], after["conditions"]
    name = lambda cs, k: cs[k].get("name") or k
    old_v, new_v = bm.get("guide_version") or "unknown", am.get("guide_version") or "unknown"
    L = [f"# AME Guide update: {old_v} → {new_v}", ""]
    if pdf_name:
        L += [f"Source PDF: `{pdf_name}`", ""]
    if d["problems"]:
        L += ["> [!CAUTION]", "> **The parse looks broken. Do not merge** until the problems below are explained."]
    elif d["site_ids_removed"] or d["now_site_only"]:
        L += ["> [!WARNING]", "> The parse looks healthy, but some existing condition pages are affected. "
              "Read **Needs attention** before merging."]
    else:
        L += ["> [!NOTE]", "> The parse looks healthy."]
    L += [">", "> " + ("Conditions, decisions or site pages changed; see below." if d["changed"] else
                       "**No changes**: the same conditions, decisions and condition pages as the current data."), ""]

    # ---- needs attention ----------------------------------------------------
    L += ["## Needs attention", ""]
    att = [f"- ❌ {p}" for p in d["problems"]]
    if d["site_ids_removed"]:
        att.append(f"- ⚠️ **{len(d['site_ids_removed'])} condition page(s) removed.** Existing links "
                   f"`?condition=<id>` to these will stop working:")
        att += _limited([f"  - `{k}` ({n})" for k, n in d["site_ids_removed"]])
    if d["now_site_only"]:
        att.append(f"- ⚠️ **{len(d['now_site_only'])} condition page(s) no longer found in the new guide.** "
                   f"After merging, these pages show \"This section was removed from the FAA guide\" instead "
                   f"of the previous guide's content (`src/data/guidance/removed_conditions.json`). Check "
                   f"whether the FAA really removed the heading or only renamed it:")
        att += _limited([f"  - `{k}` ({n}), was filled from `{p}`" for k, n, p in d["now_site_only"]])
    if d["renamed"]:
        att.append(f"- ⚠️ {len(d['renamed'])} guide heading(s) look renamed. Their id changed, so they are "
                   f"listed under *Likely renamed* below (ids are not remapped automatically).")
    if d["match_moved"]:
        att.append(f"- ⚠️ {len(d['match_moved'])} condition page(s) are now filled from a different guide heading:")
        att += _limited([f"  - `{k}` ({n}): `{o}` → `{p}`" for k, n, o, p in d["match_moved"]])
    if d["new_low_confidence"]:
        att.append(f"- ⚠️ {len(d['new_low_confidence'])} new low-confidence match(es). Check that each site "
                   f"condition shows the right guide content:")
        att += _limited([f"  - `{m['siteId']}` ← `{m['parsedId']}` ({m.get('method')}, {m.get('confidence')})"
                         for m in d["new_low_confidence"]])
    L += att or ["Nothing needs special attention."]
    L.append("")

    # ---- version and counts -------------------------------------------------
    bcnt, acnt = bm.get("counts", {}), am.get("counts", {})
    bval, aval = bm.get("validation", {}), am.get("validation", {})
    bmc, amc = before["map"].get("counts", {}), after["map"].get("counts", {})
    rows = [("Guide version", old_v, new_v),
            ("Conditions", bcnt.get("conditions"), acnt.get("conditions")),
            ("Categories", bcnt.get("categories"), acnt.get("categories")),
            ("Disposition rows placed / in guide",
             f"{bval.get('disposition_rows_placed')} / {bval.get('disposition_rows_in_guide')}",
             f"{aval.get('disposition_rows_placed')} / {aval.get('disposition_rows_in_guide')}"),
            ("Rows without a recognised decision", bval.get("rows_without_recognised_decision"),
             aval.get("rows_without_recognised_decision")),
            ("Reference pages", bcnt.get("reference_pages"), acnt.get("reference_pages")),
            ("Condition pages on the site", bmc.get("siteConditionsAfter"), amc.get("siteConditionsAfter")),
            ("Low-confidence matches", bmc.get("matchedLowConfidence"), amc.get("matchedLowConfidence"))]
    L += ["## Guide version and counts", "", "| | Before | After |", "|---|---|---|"]
    L += [f"| {label} | {b} | {a}{'' if str(a) == str(b) else ' ⬅'} |" for label, b, a in rows]
    L += ["", "## Validation issues", ""]
    L += [f"- {i}" for i in aval.get("issues", [])] or ["None reported by `build_site_data.py`."]
    L += ["", "Rows with a free-text disposition are listed in "
          "`ParsePDFChuckes/2_website_data/validation_report.md`.", ""]

    # ---- conditions ----------------------------------------------------------
    L += ["## Conditions added, removed or renamed", ""]
    sec = []
    if d["added"]:
        sec += [f"**Added ({len(d['added'])})**", ""]
        sec += _limited([f"- {name(ac, k)} (`{k}`)" for k in d["added"]]) + [""]
    if d["removed"]:
        sec += [f"**Removed ({len(d['removed'])})**", ""]
        sec += _limited([f"- {name(bc, k)} (`{k}`)" for k in d["removed"]]) + [""]
    if d["renamed"]:
        sec += [f"**Likely renamed ({len(d['renamed'])})**: new id, old id kept nowhere. Decide whether "
                f"old links need to keep working.", ""]
        sec += _limited([f"- {name(bc, r)} (`{r}`) → {name(ac, a)} (`{a}`), similarity {s}"
                         for r, a, s in d["renamed"]]) + [""]
    if d["name_changed"]:
        sec += [f"**Heading text changed, id unchanged ({len(d['name_changed'])})**", ""]
        sec += _limited([f"- `{k}`: {o} → {n}" for k, o, n in d["name_changed"]]) + [""]
    if d["site_ids_added"]:
        sec += [f"**New condition pages on the site ({len(d['site_ids_added'])})**", ""]
        sec += _limited([f"- `{k}` ({n})" for k, n in d["site_ids_added"]]) + [""]
    L += sec or ["None.", ""]

    # ---- decisions -----------------------------------------------------------
    L += ["## Decision changes", "",
          "Decisions are the guide's dispositions (issue, defer, deny, CACI, AASI, special issuance…).", ""]
    if d["site_disposition_changed"]:
        L += [f"**Overall result shown on the site changed ({len(d['site_disposition_changed'])})**", ""]
        L += _limited([f"- `{k}`: {o} → {n}" for k, o, n in d["site_disposition_changed"]]) + [""]
    if d["decision_changes"]:
        for k, ch in list(d["decision_changes"].items())[:LIST_LIMIT]:
            L += [f"### {name(ac, k)} (`{k}`)", ""]
            if "decisions" in ch:
                L.append(f"- Decisions: {_dec(ch['decisions'][0])} → {_dec(ch['decisions'][1])}")
            L += _limited([f"- Row added: {r} ({_dec(x)})" for r, x in ch.get("rows_added", [])], 10)
            L += _limited([f"- Row removed: {r} ({_dec(x)})" for r, x in ch.get("rows_removed", [])], 10)
            L += _limited([f"- Row decisions changed: {r}: {_dec(o)} → {_dec(n)}"
                           for r, o, n in ch.get("rows_decisions_changed", [])], 10)
            if ch.get("rows_reworded"):
                L.append(f"- Disposition wording changed in {len(ch['rows_reworded'])} row(s): "
                         + "; ".join(ch["rows_reworded"][:5]) + ("…" if len(ch["rows_reworded"]) > 5 else ""))
            L.append("")
        if len(d["decision_changes"]) > LIST_LIMIT:
            L += [f"…and {len(d['decision_changes']) - LIST_LIMIT} more condition(s) with changes.", ""]
    elif not d["site_disposition_changed"]:
        L += ["None.", ""]

    # ---- from site_update_report.md -----------------------------------------
    rep = report_sections(after["report"], ["Counts", "Low-confidence matches", "Site-only conditions"])
    if rep:
        L += ["## From `site_update_report.md`", "",
              "<details><summary>Counts, low-confidence matches and site-only conditions</summary>", "",
              rep.replace("\n## ", "\n### ").replace("## ", "### ", 1), "", "</details>", ""]

    L += ["---", "Generated by `ParsePDFChuckes/1_parser/update_guide.py`. Do not edit by hand. "
          "How to review: `Documentation/Updating_the_AME_Guide.md`."]
    return "\n".join(L) + "\n"


def pr_body(summary, limit=PR_BODY_LIMIT):
    """The summary, cut at a section boundary if it is too long for a PR body."""
    if len(summary) <= limit:
        return summary
    note = ("\n\n**Summary shortened for the PR.** The full version is "
            "`ParsePDFChuckes/6_docs/guide_update_summary.md` in this PR.\n")
    cut = summary.rfind("\n## ", 0, limit - len(note))
    return summary[:cut if cut > 0 else limit - len(note)] + note


def update_removed(path, d, after, old_version, new_version):
    """Record site pages whose guide heading disappeared (the site shows a removal
    notice for them); forget pages that are matched to the guide again."""
    data = _read_json(path, {})
    removed = data.get("conditions", {})
    matched = {m["siteId"] for m in after["map"].get("matched", [])}
    removed = {k: v for k, v in removed.items() if k not in matched}
    for k, name, parsed in d["now_site_only"]:
        removed[k] = OrderedDict([("name", name), ("guideHeadingId", parsed),
                                  ("lastInGuide", old_version), ("removedInGuide", new_version)])
    out = OrderedDict([
        ("description", "Site condition pages whose FAA AME Guide heading no longer exists. The site "
                        "shows a removal notice instead of the old guidance. Written by "
                        "ParsePDFChuckes/1_parser/update_guide.py; do not edit by hand."),
        ("conditions", OrderedDict(sorted(removed.items())))])
    with open(path, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
        f.write("\n")
    return removed


# ==========================================================================
# 5. Running the update
# ==========================================================================
def run_pipeline(pdf_path, out_dir):
    """run_all.sh with this Python first on PATH (it calls python3)."""
    env = dict(os.environ)
    env["PATH"] = os.path.dirname(sys.executable) + os.pathsep + env.get("PATH", "")
    bash = shutil.which("bash")
    if not bash:
        raise RuntimeError("bash is required to run run_all.sh (on Windows use Git Bash or WSL)")
    subprocess.run([bash, os.path.join(HERE, "run_all.sh"), os.path.abspath(pdf_path), out_dir],
                   cwd=HERE, env=env, check=True)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pdf", help="the new AME Guide PDF")
    ap.add_argument("--check-only", action="store_true", help="only check the PDF and its version date")
    ap.add_argument("--allow-same-version", action="store_true",
                    help="also accept a guide with the same version as the current one (no-change check)")
    ap.add_argument("--max-drop", type=float, default=MAX_DROP,
                    help="fail if conditions or disposition rows fall by more than this fraction (default %(default)s)")
    ap.add_argument("--out", help="pipeline output folder (default: a fresh temporary folder)")
    ap.add_argument("--summary", default=SUMMARY, help="where to write the change summary")
    ap.add_argument("--removed", default=REMOVED, help=argparse.SUPPRESS)
    ap.add_argument("--pr-body", help="also write the summary, shortened if needed, for a PR body")
    ap.add_argument("--github-output", help="append version=/status= lines here (GitHub Actions $GITHUB_OUTPUT)")
    a = ap.parse_args(argv)

    def outputs(**kv):
        if a.github_output:
            with open(a.github_output, "a", encoding="utf-8") as f:
                f.writelines(f"{k}={v}\n" for k, v in kv.items())

    current = load_state()["meta"].get("guide_version")
    try:
        version = read_guide_version(a.pdf)
    except GuideCheckError as e:
        print(f"REJECTED: {e}", file=sys.stderr)
        outputs(status="rejected", message=str(e))
        return REJECTED
    print(f"{os.path.basename(a.pdf)}: AME Guide version {version} (site has {current or 'none'})")
    outputs(version=version, current_version=current or "")
    if not is_newer(version, current, a.allow_same_version):
        msg = (f"The uploaded guide is version {version}, which is not newer than the version already "
               f"on the site ({current}). Nothing to update.")
        print(msg, file=sys.stderr)
        outputs(status="not-newer", message=msg)
        return NOT_NEWER
    if a.check_only:
        return OK

    before = load_state()
    out = a.out or tempfile.mkdtemp(prefix="ame_guide_update_")
    if a.out and os.path.isdir(out) and os.listdir(out):
        print(f"--out {out} is not empty; use a fresh folder", file=sys.stderr)
        return PIPELINE_FAILED
    try:
        run_pipeline(a.pdf, out)
    except (subprocess.CalledProcessError, RuntimeError) as e:
        print(f"PIPELINE FAILED: {e}", file=sys.stderr)
        outputs(status="pipeline-failed", message=f"The parser pipeline failed: {e}")
        return PIPELINE_FAILED
    if not (os.path.exists(CURRENT_PDF) and os.path.samefile(a.pdf, CURRENT_PDF)):
        shutil.copyfile(a.pdf, CURRENT_PDF)

    after = load_state()
    d = diff_states(before, after, new_version=version, max_drop=a.max_drop)
    update_removed(a.removed, d, after, before["meta"].get("guide_version"), version)
    summary = render_summary(d, before, after, pdf_name=os.path.basename(a.pdf))
    os.makedirs(os.path.dirname(a.summary), exist_ok=True)
    with open(a.summary, "w", encoding="utf-8") as f:
        f.write(summary)
    if a.pr_body:
        with open(a.pr_body, "w", encoding="utf-8") as f:
            f.write(pr_body(summary))
    print(f"\nChange summary: {os.path.relpath(a.summary, REPO)}")
    print("  changes: " + ("yes" if d["changed"] else "none"))
    for p in d["problems"]:
        print(f"  PROBLEM: {p}")
    for k, n in d["site_ids_removed"]:
        print(f"  removed condition page: {k} ({n})")
    status = "broken" if d["problems"] else ("changed" if d["changed"] else "unchanged")
    outputs(status=status, removed_pages=len(d["site_ids_removed"]))
    return BROKEN if d["problems"] else OK


if __name__ == "__main__":
    sys.exit(main())
