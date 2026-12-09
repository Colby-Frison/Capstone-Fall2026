# FAA Compliance Gap Analysis — Handoff Notes

**Pilots Guide to Medical Certification** · CS-4273 Capstone · Group F → incoming team
**As of:** December 8, 2026 (end of Fall 2026 semester)

This document lists where the project currently falls short of the FAA / federal website requirements it is expected to meet (requirement **R4** in the [Project Proposal](Resources/Project_Proposal.md)), plus the content-accuracy requirements (**R3**) that an FAA review will also check.

> **Nothing in this list has been fixed in code.** We documented the gaps instead of changing them because we were close to our final presentation. Treat every item below as open work.

---

## 1. Summary

| Area | Status | Biggest gap |
| --- | --- | --- |
| Definition of "FAA website requirements" | Not defined | No written list from the FAA. R4 cannot be verified until we have one. |
| Accessibility (Section 508 / WCAG) | Partial | Good start (semantic `h1`, `lang="en"`, passing contrast), but no landmarks, skip link, focus styles, or automated accessibility tests. |
| Federal web standards (21st Century IDEA, OMB M-23-22, USWDS) | Not started | No site header/footer, required links, search, or design system. |
| Privacy | Partial | No PII is collected (good), but there is no privacy policy page or written analytics/cookie stance. |
| Security & hosting | Not started | No security headers, hosting plan, or vulnerability disclosure policy. An ATO path is needed if the FAA hosts it. |
| Branding / official status | OK for a prototype | The site does not claim to be official, which is correct. It needs a visible "not an official FAA site" notice. |
| Content accuracy & traceability (R3) | Partial | The parser records PDF page numbers but not the AME Guide version/date. No parsed data reaches the UI yet. No mentor sign-off record. |
| Plain language & disclaimers | Partial | Disclaimers exist in the README but not on the website itself. |

**The first thing to do:** get the actual requirement list in writing (see §3). Everything in §4 is our best reading of the federal baseline, and the FAA may add or remove items.

---

## 2. What exists today

So you know what the gaps are measured against:

| Component | Location | State |
| --- | --- | --- |
| Next.js app | [web/](../web/) | Next.js 16 / React 19, App Router, TypeScript. **One index page** with a heading and one paragraph. Jest + React Testing Library tests for that page. |
| Disposition classifier | [Assignments/Ticket_2/src/](../Assignments/Ticket_2/src/) | Keyword-based `ISSUE / DEFER / DENY / SPECIAL ISSUANCE / UNKNOWN` labeling, unit-tested in Python, JS, and C++. Deterministic. |
| PDF parser (prior semesters) | [src/old/AMEParser.py](../src/old/AMEParser.py) | Extracts disposition tables from the AME Guide PDF into JSON (`page`, `condition`, `section`, `scenario`, `decision_logic`). **Not connected to the web app.** |
| Requirements | [Documentation/Resources/](Resources/) | Proposal, context/requirements, the FAA project brief PDF. |

---

## 3. Gap 0 — "FAA website requirements" are undefined (blocks everything)

**Where it comes from:** The FAA project brief ([ProjectID01_AAM-220…pdf](Resources/ProjectID01_AAM-220_Pilot_Medical_Certification_fall2026_OU.pdf)) says only *"must be within FAA acceptable framework."* Our proposal turned that into R4: *"branding, accessibility, technical, and policy constraints as directed by mentors / FAA stakeholders."* No mentor or FAA document has spelled those constraints out.

**Why it matters:** R4 is a success criterion, but nobody can test against it right now.

**Action for the next team (week 1):**
1. Ask the FAA project contacts (AAM-220 / AME Education) and, through them, the **FAA Office of Communications** for the web standards a site must meet to be published or integrated. Ask specifically for:
   - The FAA web style guide and any internal FAA web/IT orders that apply
   - Whether "integration" means a **standalone app** or **content moved into FAA.gov's existing CMS**. This decides whether Next.js stays at all.
   - The accessibility target (WCAG 2.0 AA is the legal Section 508 floor; many agencies now target 2.1 or 2.2 AA)
   - Hosting expectations (FAA-hosted, FedRAMP cloud, or demo-only)
2. Save their answer in `Documentation/Resources/` and update R4 in the proposal so it points to it.
3. Re-check §4 against that list. Remove what doesn't apply and add what's missing.

---

## 4. Gap register

**Priority key:**
- **P1** — needed before any FAA stakeholder review
- **P2** — needed before integration or hosting
- **P3** — good practice / polish

**Effort:** S = hours · M = days · L = a sprint or more

### A. Accessibility — Section 508 (29 U.S.C. § 794d), WCAG 2.x AA

| ID | Requirement | Current state | Gap / suggested fix | Pri | Effort |
| --- | --- | --- | --- | --- | --- |
| A1 | Page landmarks (`header`, `nav`, `main`, `footer`) | Only `<main>` exists ([page.tsx](../web/app/page.tsx)) | Add a site header and footer in [layout.tsx](../web/app/layout.tsx) so every page gets them. | P1 | S |
| A2 | "Skip to main content" link (WCAG 2.4.1) | None | Add as the first focusable element in the layout. | P1 | S |
| A3 | Visible keyboard focus (WCAG 2.4.7) | Not styled; untested | Add a `:focus-visible` style. Tab through every page as part of manual QA. | P1 | S |
| A4 | Links distinguishable from text (WCAG 1.4.1) | [globals.css](../web/app/globals.css) sets `a { text-decoration: none; color: inherit; }`, so links will look like plain text once added | Remove that rule or give links an underline or other non-color cue. | P1 | S |
| A5 | Reflow at 400% zoom / 320 px (WCAG 1.4.10) | `html, body { overflow-x: hidden; }` in [globals.css](../web/app/globals.css) can hide content instead of reflowing it | Remove it and fix any overflow at the source. Test at 320 px width and 400% zoom. | P2 | S |
| A6 | Readable typography | `h1` uses `letter-spacing: -2.4px` ([page.module.css](../web/app/page.module.css)) | Not a strict failure, but tight tracking hurts readability. Use normal spacing (USWDS defaults handle this). | P3 | S |
| A7 | Color contrast (WCAG 1.4.3) | **Passes today:** `#666` on `#fff` ≈ 5.7:1, dark mode `#999` on `#000` ≈ 7.4:1 | Nothing to fix now, but there is no automated check, so new colors (especially disposition badges) could regress it. Don't use color alone to show ISSUE/DEFER/DENY. | P2 | S |
| A8 | Automated accessibility testing | None | Add `jest-axe` to component tests and run Lighthouse or axe in CI. Note that automated tools catch only some issues, so a manual screen-reader pass (NVDA/VoiceOver) is still needed. | P1 | M |
| A9 | Accessibility statement page | None | Required link on federal sites (see B3). Give a contact for accessibility issues. | P2 | S |
| A10 | Accessible search and results (future) | Search not built | When built: labeled input, results count announced via `aria-live`, headings per result, and disposition shown as text, not only an icon or color. | P1 | M |
| A11 | Source PDFs accessible | Links to FAA PDFs are planned | Linked PDFs should be the FAA's own published (tagged) versions. Don't re-host the team's subset PDFs. | P3 | S |

### B. Federal website standards — 21st Century IDEA (Pub. L. 115-336), OMB M-23-22, U.S. Web Design System

| ID | Requirement | Current state | Gap / suggested fix | Pri | Effort |
| --- | --- | --- | --- | --- | --- |
| B1 | Consistent federal look (USWDS is the expected design system) | Next.js template styles and Geist font | Adopt **USWDS** (`@uswds/uswds`) or confirm with the FAA that FAA.gov styling applies instead. Do this before building more UI so you don't restyle twice. | P1 | M |
| B2 | Site search | None (it is the core MVP feature and not yet built) | Build search over the structured dataset. This is both a product requirement and an IDEA requirement. | P1 | L |
| B3 | Required federal footer links (M-23-22): About, Accessibility, FOIA, No FEAR Act, Office of Inspector General, Privacy Policy, USA.gov, Vulnerability Disclosure, Budget & Performance | None | For the **prototype**, add only About, Accessibility, Privacy, and Disclaimer pages owned by the team. The rest are agency links the FAA supplies at integration. **Don't add FAA links that suggest the site is official** (see F1). | P2 | S |
| B4 | Mobile-friendly | Basic responsive CSS exists (one 600 px breakpoint) | Test on real phone sizes once there is real content. | P2 | S |
| B5 | Plain language (Plain Writing Act of 2010) | Intro text is plain. No condition content exists yet. | Set a reading-level target (e.g. 8th grade) for summaries. Keep the FAA's exact wording next to the plain-language summary (see C3). | P1 | M |
| B6 | Language access (EO 13166) | English only | Ask the FAA whether Spanish is expected. Don't machine-translate medical content without review. | P3 | L |
| B7 | Customer feedback | None | Don't add a survey or feedback form without FAA approval. A form given to 10+ members of the public can trigger the **Paperwork Reduction Act**. A "Contact the FAA" link is safe. | P3 | S |

### C. Content accuracy, traceability, and disclaimers (R3; Information Quality Act guidelines)

| ID | Requirement | Current state | Gap / suggested fix | Pri | Effort |
| --- | --- | --- | --- | --- | --- |
| C1 | Every displayed rule traces to its source | Parser JSON has `page` but **no source file name, AME Guide version, or publish date** ([AMEParser.py](../src/old/AMEParser.py) `build_rule`) | Add `source_document`, `source_version`, and `source_url` fields. The parser already finds the "Guide for Aviation Medical Examiners – Version …" header, so capture it. Show the source and version on every result page. | P1 | S |
| C2 | Stale-content detection | None | The AME Guide is updated regularly. Record the version in the dataset, show "Guidance current as of …" in the UI, and document how to re-run the parser. | P1 | M |
| C3 | No invented medical rules | Classifier is deterministic keyword matching, which is good, but `UNKNOWN` results have no defined UI behavior | Never show `UNKNOWN` as a guess. Show "See the AME Guide" plus a link instead. Keep the FAA's original disposition text visible next to any plain-language summary. | P1 | S |
| C4 | Mentor verification record | Spot-checks are mentioned in the proposal but not recorded | Add a verification log (condition, source page, version, who checked, date, result) in `Documentation/`. FAA reviewers will ask for this. | P1 | S |
| C5 | On-site disclaimer | Disclaimer only in [README.md](../README.md) and the proposal | Show on every page (footer) and on every result: *not an official FAA product; not medical advice; outcomes decided by AME/FAA; covers known conditions only.* | P1 | S |
| C6 | Health-first and encouraging tone (stakeholder requirement) | Not yet in UI | Add the "get healthy, see your physician first" message on the home page. Mental-health content especially needs careful, non-alarming wording that mentors have reviewed. | P1 | S |
| C7 | AI features stay deterministic | No AI in the current build | If AI search is added later (the brief mentions it), it may only *find* existing records. It must never write a disposition. Show the source record, not generated text. | P2 | — |
| C8 | Medication guidance | Not parsed or displayed | Medication rules must come from FAA sources (AME Guide pharmaceuticals section / "Do Not Issue – Do Not Fly" lists), with the same traceability as C1. | P2 | L |

### D. Privacy — E-Government Act § 208, OMB M-10-22 (cookies/analytics), M-10-23 (third-party sites)

| ID | Requirement | Current state | Gap / suggested fix | Pri | Effort |
| --- | --- | --- | --- | --- | --- |
| D1 | No PII collection | No accounts, forms, or storage | Keep it that way. **Search queries can be sensitive health data**, so don't log them server-side or send them to third-party analytics. | P1 | — |
| D2 | Privacy policy page | None | Add a short page: what is collected (nothing), cookies (none), analytics (none, or which). | P2 | S |
| D3 | Cookies / web measurement | None used today | If analytics are added, use the GSA **Digital Analytics Program** (expected by M-23-22) or none. Don't add Google Analytics, pixels, or session-replay tools. | P2 | S |
| D4 | Third-party content and outbound links | `next/font/google` is used, but fonts are self-hosted at build time, so no runtime call goes to Google (OK) | Keep it that way: no third-party embeds. Mark external links (e.g. to MedXPress) clearly as leaving the site. | P3 | S |
| D5 | Stale wizard / `localStorage` guidance | [Step1a_Identify_Technologies.md](../Assignments/Ticket_2/src/Step1a_Identify_Technologies.md) still describes a wizard with `localStorage` auto-save, which is now out of scope | Don't implement it. Saving medical history in the browser conflicts with the privacy stance. Treat that document as historical. | P3 | S |

### E. Security and hosting — OMB M-15-13 (HTTPS), CISA BOD 18-01 & 20-01, FISMA/FedRAMP

| ID | Requirement | Current state | Gap / suggested fix | Pri | Effort |
| --- | --- | --- | --- | --- | --- |
| E1 | HTTPS only, with HSTS | No hosting yet | Any demo host must be HTTPS-only. Add `Strict-Transport-Security`. | P2 | S |
| E2 | Security headers | [next.config.ts](../web/next.config.ts) sets no headers | Add `headers()` with Content-Security-Policy, `X-Content-Type-Options: nosniff`, `Referrer-Policy`, `frame-ancestors`/`X-Frame-Options`, and `Permissions-Policy`. | P2 | S |
| E3 | Vulnerability disclosure policy (BOD 20-01) | None | The FAA provides this at integration. Note it in the integration checklist. | P2 | — |
| E4 | Dependency hygiene | No `npm audit`, Dependabot, or CI | Add CI (lint, test, build, `npm audit`) and Dependabot. Next.js has had security advisories, so keep it patched. | P2 | S |
| E5 | Authority to Operate (ATO) / FedRAMP hosting | Hosting is "TBD" | If the FAA will host it, it needs an ATO under FISMA, and any cloud host must be FedRAMP-authorized. This is FAA-driven and long-lead, so raise it early. A **static export** (`output: 'export'`, no server) makes approval much simpler. Consider designing for that. | P2 | L |
| E6 | `.gov` domain | N/A for prototype | A public federal site needs a `.gov` domain. Prototype URLs should stay obviously non-official. | P3 | — |

### F. Branding and official status

| ID | Requirement | Current state | Gap / suggested fix | Pri | Effort |
| --- | --- | --- | --- | --- | --- |
| F1 | Don't imply official status before authorization | No FAA logo, seal, or ".gov banner" in the app | **Keep it this way.** Don't add the FAA logo or the "An official website of the United States government" banner until the FAA approves it. Add a visible "Student prototype — not an official FAA website" notice (pairs with C5). | P1 | S |
| F2 | FAA brand standards at integration | None | Get the FAA brand/style guide via the Office of Communications (see §3). | P2 | — |
| F3 | Page titles and metadata | `title` and `description` set in [layout.tsx](../web/app/layout.tsx) | Give each page a unique `<title>` once more pages exist (also WCAG 2.4.2). | P3 | S |

---

## 5. Suggested order of work for the next team

1. **Get requirements in writing** (§3). This is a dependency for everything else.
2. **Pick the design system** (B1), because it determines how every page is built.
3. **Layout shell:** header, footer, skip link, focus styles, disclaimer, and "not official" notice (A1–A4, C5, F1). These are small, low-risk changes that clear many P1 items.
4. **Data traceability:** add source/version fields to the parser output and start the verification log (C1, C2, C4).
5. **Search + results** built accessible from the start (B2, A10, C3).
6. **CI with accessibility tests and security headers** (A8, E2, E4).
7. **Hosting / ATO conversation** with the FAA (E5). Start early; it has long lead times.

---

## 6. Open questions for mentors / FAA

- What written web standards apply (FAA style guide, internal orders, WCAG level)?
- Standalone app, or content delivered into FAA.gov's CMS?
- Who signs off on medical content accuracy, and in what form?
- Is Spanish (or other language) support expected?
- Is a demo host acceptable for stakeholder review, and are there constraints on it?
- Is AI-assisted search still wanted, given the "deterministic" requirement (R3)?

---

## 7. References

- Section 508 standards — <https://www.section508.gov/>
- WCAG 2.2 — <https://www.w3.org/TR/WCAG22/>
- 21st Century Integrated Digital Experience Act (Pub. L. 115-336) — guidance indexed on <https://digital.gov/>
- OMB M-23-22, *Delivering a Digital-First Public Experience* (Sept. 2023) — guidance indexed on <https://digital.gov/>
- U.S. Web Design System — <https://designsystem.digital.gov/>
- Plain Language guidelines — <https://www.plainlanguage.gov/>
- Digital Analytics Program — <https://digital.gov/guides/dap/>
- CISA BOD 18-01 / 20-01 — <https://www.cisa.gov/directives>
- FedRAMP — <https://www.fedramp.gov/>
- FAA Guide for Aviation Medical Examiners — <https://www.faa.gov/ame_guide>

> The federal requirements above are the general baseline for public federal websites, compiled by the student team. They are **not** a confirmed FAA requirement list. Verify them with the FAA (§3) before treating them as binding.
