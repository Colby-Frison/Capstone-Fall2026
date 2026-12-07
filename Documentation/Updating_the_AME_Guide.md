# Updating the AME Guide

The FAA publishes a new *Guide for Aviation Medical Examiners* on the last
Wednesday of most months. This page explains how to put a new version on the
website. You do not need to install anything or write code: you upload the PDF
on GitHub, wait for an automatic check, read the summary and click **Merge**.

The website only changes when a pull request is merged into `main`. Nothing you
upload goes live by itself.

---

## 1. Start the update

Pick **one** of these two ways.

### A. Let GitHub download it from the FAA (easiest)

1. Open the repository on GitHub and click the **Actions** tab.
2. In the list on the left, click **Update AME Guide**.
3. Click **Run workflow**. The box already has the FAA's link to the guide
   (`https://www.faa.gov/ame_guide/media/ame_guide.pdf`). Only change it if the
   FAA moved the file.
4. Click the green **Run workflow** button.

### B. Upload a PDF you downloaded yourself

1. Download the guide PDF from <https://www.faa.gov/ame_guide>.
2. On GitHub, open the **`guide-updates`** folder.
3. Click **Add file → Upload files** and drag the PDF in.
4. Under **Commit changes**, choose **"Create a new branch for this commit and
   start a pull request"**. Do *not* choose "Commit directly to the main
   branch". Click **Propose changes**.
5. GitHub may show an "Open a pull request" page for your upload. You can close
   it without creating that pull request: the update workflow opens its own
   pull request (step 3 below). If you did create one, close it once the
   workflow's pull request appears.

Upload **one** PDF at a time. Its file name does not matter.

## 2. Wait for the check (about 10 minutes)

On the **Actions** tab you will see an *Update AME Guide* run. It:

1. checks that the file really is a PDF and really is the AME Guide, and reads
   the date printed on its first page ("Updated MM/DD/YYYY");
2. **stops** if that date is the same as, or older than, the guide already on
   the site. There is nothing to do in that case;
3. reads the whole guide and rebuilds the website's condition data;
4. runs all of the project's tests;
5. opens a **pull request** called *Update AME Guide to MM/DD/YYYY*.

| What you see on the run | What it means |
|---|---|
| ✅ green, with a pull request link | Ready for review (step 3 below). |
| ✅ green, "Nothing to update" | You started it from the Actions tab and the FAA has not published a newer guide yet. Nothing to do. |
| ❌ red, "Nothing to update" | The PDF you uploaded is not newer than the guide on the site. Delete the branch you uploaded it to (**Branches** page → 🗑). |
| ❌ red, "The file was not accepted" | It is not a PDF, or not the AME Guide, or has no date on page 1. Check you downloaded the right file, delete the branch you uploaded it to, and try again. |
| ❌ red, with a **draft** pull request | The guide was read but something looks wrong, or a test failed. Open the pull request and read **Needs attention**. Ask a developer before merging. |
| ❌ red, "The parser failed" | The parser crashed (the FAA may have changed the PDF's layout). Ask a developer and send them the link to the run. |

## 3. Review the pull request

Open the pull request (link on the run page, or the **Pull requests** tab). The
description is the change summary. Read it from the top.

### What the summary shows

- **The box at the top** says whether the parse looks healthy, and whether
  anything changed.
- **Needs attention**: read every line here.
  - ❌ lines mean the parse looks broken. The pull request is a *draft* and
    must not be merged. Examples:
    - far fewer conditions or disposition rows than before, or rows that could
      not be placed in a condition;
    - a heading that looks like a fragment (it starts with a lowercase letter,
      with "or"/"and", or with punctuation, such as
      "or cataract surgery with Lens Implant.)");
    - a condition whose number of rows changed by more than half (for example a
      table split into one row per printed line);
    - new rows without a recognised decision (issue, defer, deny…) in a
      condition that had none before.

    These usually mean the FAA changed the PDF's layout and the parser needs a
    fix, not that the guidance changed.
  - ⚠️ **Condition pages removed**: links to these pages
    (`…?condition=<id>`) will stop working unless a redirect is added (see
    *Redirect old links* below). Bookmarks, shared links and search engines may
    point at them.
  - ⚠️ **No longer found in the new guide**: after merging, these pages show
    "This section was removed from the FAA guide on <date>" instead of the old
    guidance, and they disappear from browse and search. If the FAA only renamed
    the heading, ask a developer before merging.
  - ⚠️ **Look renamed**: the FAA changed a heading, so it got a new id. Ids are
    never changed automatically; a developer decides whether the old link must
    keep working.
  - ⚠️ **Now filled from a different guide heading** / **new low-confidence
    matches**: the site matched one of its condition pages to a guide heading
    by similar wording. Check those pages show the right content.
- **Guide version and counts**: old and new numbers side by side; ⬅ marks a
  change. Small changes are normal. Large drops are not.
- **Validation issues**: problems the parser found itself. Should say "None".
- **Conditions added, removed or renamed**.
- **Decision changes**: conditions where the FAA changed a result (issue,
  defer, deny, CACI, AASI, special issuance…), added or removed a row, or
  reworded a disposition.
- **From site_update_report.md** (click to expand): how the guide was matched to
  the site's condition pages.

### What to check by hand

1. **Open the preview.** Vercel normally adds a *Preview* link to the pull
   request after a few minutes. Open it and look at:
   - 3–5 conditions listed under **Decision changes**: compare the result and
     "what to bring" with the same condition in the new PDF;
   - every condition under **Needs attention**;
   - one or two conditions that did *not* change, to make sure nothing broke.
2. **Check the numbers.** Conditions and disposition rows should be close to
   the previous version. "Placed / in guide" must be the same number twice.
3. **Removed pages.** If a page is listed as removed, check the FAA really
   dropped that condition from the guide (search the PDF for its name). If it
   was renamed or merged into another condition, add a redirect (below).
4. **Tests.** The top of the description says whether the tests passed.

## 4. Merge, or not

- **All good:** click **Merge pull request**. Vercel publishes the website
  within a few minutes. Open the live site and check one changed condition.
- **Not sure:** leave a comment on the pull request and ask a developer. Do not
  merge a **draft** pull request.
- **Wrong file or bad parse:** click **Close pull request**. Nothing changes on
  the site. Delete the branch you uploaded the PDF to.

To run the update again for the same version (for example after a developer
fixed the parser), close the open pull request first. The workflow does not
replace a pull request that is already open.

### Redirect old links

When a condition page is removed or renamed, old `?condition=<old id>` links
can send visitors to its replacement. Edit
`src/data/guidance/condition_redirects.json` on the update pull request's
branch (pencil icon on GitHub) and add a line under `"redirects"`:

```json
"redirects": {
  "old-condition-id": "new-condition-id"
}
```

The left side is the old id and the right side is a condition id that exists
after the update. The tests check both, so a typo makes the pull request fail.

## 5. Roll back a bad update

If a merged update turns out to be wrong:

1. Open the merged pull request on GitHub.
2. Click **Revert** (near the bottom). GitHub opens a new pull request that
   undoes the update.
3. Merge that pull request. The website goes back to the previous guide within a
   few minutes.

---

## For developers

### Run it locally

```bash
python -m pip install -e ".[dev]"
python src/scripts/capstone.py update-guide path/to/new_ame_guide.pdf
```

This does the same as the workflow apart from the pull request:

1. checks the PDF and its version,
2. runs `ParsePDFChuckes/1_parser/run_all.sh` in a fresh temporary folder,
3. replaces `ParsePDFChuckes/1_parser/ame_guide.pdf`,
4. writes `ParsePDFChuckes/6_docs/guide_update_summary.md`,
5. runs `capstone.py test`.

Then review the summary and `git diff`, and commit on a branch.

Useful options:

- `--check-only`: run the PDF and version checks without parsing.
- `--allow-same-version`: re-run the current guide. Expect "No changes".
- `--skip-tests`: skip `capstone.py test`.

The work is done by `ParsePDFChuckes/1_parser/update_guide.py`. Its exit codes
are:

| Code | Meaning |
|---|---|
| 0 | Updated, and the parse looks healthy |
| 1 | Updated, but the parse looks broken |
| 2 | File rejected |
| 3 | Not newer than the current guide |
| 4 | The pipeline failed |

`update_guide.py --max-drop` sets how big a drop in conditions or disposition
rows counts as broken. The default is 10%. Requires bash (on Windows, use
Git Bash or WSL).

### What the update writes

- `ParsePDFChuckes/1_parser/ame_guide.pdf`
- `ParsePDFChuckes/2_website_data/`
- `ParsePDFChuckes/3_full_extraction/` (`sections.json`, `validation.json`,
  `disposition_tables.csv`)
- `src/data/guidance/parsed_conditions.json` and `parsed_condition_map.json`
- `src/data/guidance/removed_conditions.json`: site pages whose guide heading
  disappeared. The site shows a removal notice for them. An entry is dropped
  again if a later guide brings the heading back.
- `ParsePDFChuckes/6_docs/site_update_report.md` and
  `guide_update_summary.md`

All of these are generated. Re-run the update instead of editing them. The one
hand-edited file is `src/data/guidance/condition_redirects.json` (old id → new
id), checked by `src/apps/web/src/condition.redirects.test.ts`.

`src/data/guidance/ame_guide.normalized.json` (from the older `ame_parser`
package, `capstone.py parse`) is **not** regenerated. The site still loads it,
and the ids of the 149 conditions matched to it come from that file. Keeping it
fixed is what keeps those `?condition=<id>` links stable across guide updates.

### Repository setup the workflow needs

- **Settings → Actions → General → Workflow permissions:** "Read and write
  permissions" and **"Allow GitHub Actions to create and approve pull
  requests"**.
- Optional: a `GUIDE_UPDATE_TOKEN` secret (a fine-grained token with Contents
  and Pull requests read/write on this repository). Pull requests opened with
  the default token do not trigger the **CI** workflow. The update workflow
  runs the full test suite itself and reports the result in the pull request,
  but required status checks would never report. With the secret set, CI runs
  normally.

### Source PDFs in git

The FAA guide is public. `ParsePDFChuckes/1_parser/ame_guide.pdf` is kept in git
so that the update can be reviewed and rolled back. The uploaded copy in
`guide-updates/` (on the uploader's branch) is deleted by the update pull request. See
[Guidance data privacy](Guidance_Data_Privacy.md).
