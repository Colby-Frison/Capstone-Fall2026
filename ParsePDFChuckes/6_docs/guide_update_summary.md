# AME Guide update: 08/26/2026 → 08/26/2026

Source PDF: `ame_guide.pdf`

> [!NOTE]
> The parse looks healthy.
>
> Conditions, decisions or site pages changed; see below.

## Needs attention

Nothing needs special attention.

## Guide version and counts

| | Before | After |
|---|---|---|
| Guide version | 08/26/2026 | 08/26/2026 |
| Conditions | 185 | 185 |
| Categories | 21 | 21 |
| Disposition rows placed / in guide | 510 / 510 | 504 / 504 ⬅ |
| Rows without a recognised decision | 14 | 12 ⬅ |
| Reference pages | 195 | 195 |
| Condition pages on the site | 211 | 211 |
| Low-confidence matches | 4 | 4 |

## Validation issues

None reported by `build_site_data.py`.

Rows with a free-text disposition are listed in `ParsePDFChuckes/2_website_data/validation_report.md`.

## Conditions added, removed or renamed

None.

## Decision changes

Decisions are the guide's dispositions (issue, defer, deny, CACI, AASI, special issuance…).

**Overall result shown on the site changed (1)**

- `perilymph-fistula-plf`: issue → deferral

### Guillain-Barre Syndrome (`guillain-barre-syndrome`)

- Row added: A Single episode, No complications, Fully resolved and recovered with a minimum of six (6)… (issue)
- Row removed: A Single episode, ((none recognised))
- Row removed: No complications, Fully resolved and recovered with a minimum of six (6) months stability (issue)

### Head Injury or Brain Injury (`head-injury-or-brain-injury`)

- Row added: C Moderate BRAIN Injury This includes: - LOC, AOC, or PTA 1 to 24 hours - Non-depressed sk… (defer, special_issuance)
- Row removed: C Moderate BRAIN Injury This includes: - LOC, AOC, or PTA 1 to 24 hours - Non-depressed sk… (defer, special_issuance)
- Row removed: deposition, go to Row D. (defer, special_issuance)

### Labyrinthitis (`labyrinthitis`)

- Row removed: (row without condition text) (defer)
- Row decisions changed: B Current symptoms: issue → defer

### Meniere’s Disease (`menieres-disease`)

- Row added: B The FIRST time the condition is reported to the FAA. (defer, special_issuance)
- Row removed: B The FIRST time the (issue, defer)
- Row removed: condition is reported to the FAA. (defer, special_issuance)

### Neurofibromatosis (`neurofibromatosis`)

- Row added: A Neurofibromatosis Type 1 (NF1) von Recklinghausen disease (defer, special_issuance)
- Row removed: A Neurofibromatosis ((none recognised))
- Row removed: Type 1 (NF1) von Recklinghausen disease (defer, special_issuance)

### Perilymph Fistula (PLF) (`perilymph-fistula-plf`)

- Row added: B FIRST time the condition is reported to the FAA OR A new episode Within the last 5 years… (defer, special_issuance)
- Row removed: B FIRST time the condition is (issue)
- Row removed: reported to the FAA OR A new episode Within the last 5 years. (defer, special_issuance)

## From `site_update_report.md`

<details><summary>Counts, low-confidence matches and site-only conditions</summary>

### Counts

| | Count |
|---|---|
| Site conditions before | 175 |
| Parsed conditions | 185 |
| Matched → updated with parsed data | 149 (5 of them OneGuide-only) |
| …of which low-confidence | 4 |
| Parsed-only → added | 36 |
| Site-only (no parsed match, kept) | 5 |
| OneGuide duplicates of an AME condition (left as-is) | 21 |
| Site conditions after | 211 |

### Low-confidence matches

| Site condition | Parsed condition | Method | Confidence |
|---|---|---|---|
| Acute or Chronic Disease (`acute-or-chronic-disease`) | INNER EAR ACUTE OR CHRONIC DISEASE (`inner-ear`) | contained-in-guide-heading | 0.75 |
| ALS - Amyotrophic Lateral Sclerosis aka (Lou Gehrig's (`als-amyotrophic-lateral-sclerosis-aka-lou-gehrig-s`) | AMYOTROPHIC LATERAL SCLEROSIS (ALS) aka LOU GEHRIG'S DISEASE And Other MOTOR NEURON DISEASES (01/25/2023) (`amyotrophic-lateral-sclerosis-als-aka-lou-gehrigs-disease`) | token-subset | 0.7 |
| Cerebrovascular Accident (CVA) or Transient Ischemic Attack (TIA) (`cerebrovascular-accident-cva-or-transient-ischemic-attack-tia`) | STROKE Cerebrovascular Accident (CVA) or Transient Ischemic Attack (TIA) (`stroke`) | contained-in-guide-heading | 0.75 |
| Hypertrophic Cardiomyopathy (HCM), (`hypertrophic-cardiomyopathy-hcm`) | Hypertrophic Cardiomyopathy (HCM), Hypertrophic Obstructive Cardiomyopathy (HOCM), or Idiopathic Hypertrophic Subaortic Stenosis (IHSS) (`hypertrophic-cardiomyopathy-hcm-hypertrophic-obstructive-cardiomyopathy-hocm-or-idiopathic`) | contained-in-guide-heading | 0.75 |

### Site-only conditions (no parsed match — kept for review)

- AVM (Arteriovenous Malformation) of the nervous (`avm-arteriovenous-malformation-of-the-nervous`, OneGuide)
- Brain Tumor (intracranial tumor) or Brain Cancer (`brain-tumor-intracranial-tumor-or-brain-cancer`, OneGuide)
- HEAD INJURY or BRAIN INJURYConcussion, Closed (`head-injury-or-brain-injuryconcussion-closed`, OneGuide)
- Head Injury or Remote Brain Injury (`head-injury-or-remote-brain-injury`, OneGuide)
- Multiple Sclerosis (MS); Neuromyelitis Optica Spectrum (`multiple-sclerosis-ms-neuromyelitis-optica-spectrum`, OneGuide)

</details>

---
Generated by `ParsePDFChuckes/1_parser/update_guide.py`. Do not edit by hand. How to review: `Documentation/Updating_the_AME_Guide.md`.
