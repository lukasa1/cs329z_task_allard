# Reference sources

All files retrieved 2026-11-23. Each file starts with a 3-line header (citation/title, source URL, retrieval date), followed by the text converted mechanically from the official source markup. No body text was written or paraphrased by hand.

## 38 CFR (`38cfr/`)

Source: eCFR Versioner API (National Archives / GPO), issue date 2026-08-27 (the latest Title 38 issue date reported by https://www.ecfr.gov/api/versioner/v1/titles.json on the retrieval date; eCFR "up to date as of" 2026-11-20).

How obtained: `curl --compressed -H "Accept: application/xml" <URL>` (the endpoint returns HTTP 406 unless the request permits response compression), then the section XML was converted to plain text by script.

Conversion conventions (the only non-source characters in the body):
- Tables are rendered one row per line with cells separated by ` | `; a line of dashes follows the header rows; table captions precede the table. Spanned header cells (rowspan/colspan) are not re-aligned, so multi-row headers may look offset.
- Indentation inside rating-schedule tables reflects the source's hanging-indent levels.
- Superscript footnote markers are written `^1`, `^2`, etc.; subscripts are written as plain digits.
- Italics/bold are dropped. Three images in 4.71a (range-of-motion plates) are replaced by `[Graphic omitted: <eCFR graphic URL>]`.

| File | Source URL |
|---|---|
| `38cfr/38cfr_3.155.txt` | https://www.ecfr.gov/api/versioner/v1/full/2026-08-27/title-38.xml?part=3&section=3.155 |
| `38cfr/38cfr_3.156.txt` | https://www.ecfr.gov/api/versioner/v1/full/2026-08-27/title-38.xml?part=3&section=3.156 |
| `38cfr/38cfr_3.160.txt` | https://www.ecfr.gov/api/versioner/v1/full/2026-08-27/title-38.xml?part=3&section=3.160 |
| `38cfr/38cfr_3.2501.txt` | https://www.ecfr.gov/api/versioner/v1/full/2026-08-27/title-38.xml?part=3&section=3.2501 |
| `38cfr/38cfr_3.303.txt` | https://www.ecfr.gov/api/versioner/v1/full/2026-08-27/title-38.xml?part=3&section=3.303 |
| `38cfr/38cfr_3.307.txt` | https://www.ecfr.gov/api/versioner/v1/full/2026-08-27/title-38.xml?part=3&section=3.307 |
| `38cfr/38cfr_3.309.txt` | https://www.ecfr.gov/api/versioner/v1/full/2026-08-27/title-38.xml?part=3&section=3.309 |
| `38cfr/38cfr_3.310.txt` | https://www.ecfr.gov/api/versioner/v1/full/2026-08-27/title-38.xml?part=3&section=3.310 |
| `38cfr/38cfr_3.317.txt` | https://www.ecfr.gov/api/versioner/v1/full/2026-08-27/title-38.xml?part=3&section=3.317 |
| `38cfr/38cfr_3.320.txt` | https://www.ecfr.gov/api/versioner/v1/full/2026-08-27/title-38.xml?part=3&section=3.320 |
| `38cfr/38cfr_3.400.txt` | https://www.ecfr.gov/api/versioner/v1/full/2026-08-27/title-38.xml?part=3&section=3.400 |
| `38cfr/38cfr_4.114.txt` | https://www.ecfr.gov/api/versioner/v1/full/2026-08-27/title-38.xml?part=4&section=4.114 |
| `38cfr/38cfr_4.130.txt` | https://www.ecfr.gov/api/versioner/v1/full/2026-08-27/title-38.xml?part=4&section=4.130 |
| `38cfr/38cfr_4.25.txt` | https://www.ecfr.gov/api/versioner/v1/full/2026-08-27/title-38.xml?part=4&section=4.25 |
| `38cfr/38cfr_4.26.txt` | https://www.ecfr.gov/api/versioner/v1/full/2026-08-27/title-38.xml?part=4&section=4.26 |
| `38cfr/38cfr_4.71a.txt` | https://www.ecfr.gov/api/versioner/v1/full/2026-08-27/title-38.xml?part=4&section=4.71a |
| `38cfr/38cfr_4.87.txt` | https://www.ecfr.gov/api/versioner/v1/full/2026-08-27/title-38.xml?part=4&section=4.87 |
| `38cfr/38cfr_4.97.txt` | https://www.ecfr.gov/api/versioner/v1/full/2026-08-27/title-38.xml?part=4&section=4.97 |
| `38cfr/38cfr_3.104.txt` | https://www.ecfr.gov/api/versioner/v1/full/2026-08-27/title-38.xml?part=3&section=3.104 |
| `38cfr/38cfr_3.2500.txt` | https://www.ecfr.gov/api/versioner/v1/full/2026-08-27/title-38.xml?part=3&section=3.2500 |
| `38cfr/38cfr_3.2502.txt` | https://www.ecfr.gov/api/versioner/v1/full/2026-08-27/title-38.xml?part=3&section=3.2502 |
| `38cfr/38cfr_3.2601.txt` | https://www.ecfr.gov/api/versioner/v1/full/2026-08-27/title-38.xml?part=3&section=3.2601 |

## VA M21-1 Adjudication Procedures Manual (`m21-1/`)

Source: VA KnowVA knowledge base (knowva.ebenefits.va.gov), public customer portal 554400000001018.

How obtained: the portal's underlying eGain article web service, `curl -H "Accept: application/json" "https://www.knowva.ebenefits.va.gov/system/ws/v11/ss/article/<articleId>?portalId=554400000001018&$lang=en-us&usertype=customer"` (the `usertype=customer` parameter is required). Article IDs were taken from the M21-1 Table of Contents article (ID 554400000073398) fetched the same way. The JSON `content` field (HTML) was converted to plain text by script.

Conversion conventions (the only non-source characters in the body):
- `=== ... ===` marks topic headings (h2), `--- ... ---` marks block labels (h3, e.g. `II.iii.2.A.1.a. ...`).
- Bullets are written `- ` with two-space indentation per nesting level.
- Bordered tables are rendered one row per line, cells separated by ` | `; bullets inside a table cell are flattened onto the row line as ` - item`; a table nested in a cell is written `[row || row]`.
- Hyperlink targets, bold/italics and images are dropped (`[Image omitted]`). The "Previous Section / Next Section" navigation line is kept as in the source.

| File | Manual section | Article ID | Last modified (per API) | Source URL |
|---|---|---|---|---|
| `m21-1/M21-1_II.iii.1.A.txt` | M21-1, Part II, Subpart iii, Chapter 1, Section A - Applications for Benefits | 554400000174869 | 02 Apr 2026 | https://www.knowva.ebenefits.va.gov/system/ws/v11/ss/article/554400000174869?portalId=554400000001018&$lang=en-us&usertype=customer |
| `m21-1/M21-1_II.iii.2.A.txt` | M21-1, Part II, Subpart iii, Chapter 2, Section A - Intent to File (ITF) | 554400000174873 | 03 Aug 2026 | https://www.knowva.ebenefits.va.gov/system/ws/v11/ss/article/554400000174873?portalId=554400000001018&$lang=en-us&usertype=customer |
| `m21-1/M21-1_II.iii.2.B.txt` | M21-1, Part II, Subpart iii, Chapter 2, Section B - Supplemental Claims | 554400000174874 | 21 Sep 2026 | https://www.knowva.ebenefits.va.gov/system/ws/v11/ss/article/554400000174874?portalId=554400000001018&$lang=en-us&usertype=customer |
| `m21-1/M21-1_II.iii.2.C.txt` | M21-1, Part II, Subpart iii, Chapter 2, Section C - Claims for Increase | 554400000174875 | 28 Aug 2025 | https://www.knowva.ebenefits.va.gov/system/ws/v11/ss/article/554400000174875?portalId=554400000001018&$lang=en-us&usertype=customer |
| `m21-1/M21-1_V.ii.2.D.txt` | M21-1, Part V, Subpart ii, Chapter 2, Section D - Secondary Service Connection (SC) and Aggravation of Non-Service-Connected (NSC) Disabilities | 554400000180484 | 01 May 2026 | https://www.knowva.ebenefits.va.gov/system/ws/v11/ss/article/554400000180484?portalId=554400000001018&$lang=en-us&usertype=customer |
| `m21-1/M21-1_VIII.ii.1.A.txt` | M21-1, Part VIII, Subpart ii, Chapter 1, Section A - General Information on Presumptive Service Connection (SC) for Persian Gulf Veterans | 554400000177434 | 06 Jun 2025 | https://www.knowva.ebenefits.va.gov/system/ws/v11/ss/article/554400000177434?portalId=554400000001018&$lang=en-us&usertype=customer |
| `m21-1/M21-1_VIII.ii.2.A.txt` | M21-1, Part VIII, Subpart ii, Chapter 2, Section A - General Information on Claims Based on Exposure to Burn Pits and Other Toxins, Including Fine Particulate Matter (BPOT) | 554400000177441 | 06 Jun 2025 | https://www.knowva.ebenefits.va.gov/system/ws/v11/ss/article/554400000177441?portalId=554400000001018&$lang=en-us&usertype=customer |
| `m21-1/M21-1_VIII.ii.2.B.txt` | M21-1, Part VIII, Subpart ii, Chapter 2, Section B - Developing Claims Based On Exposure to Burn Pits and Other Toxins, Including Fine Particulate Matter (BPOT) | 554400000177442 | 25 Nov 2025 | https://www.knowva.ebenefits.va.gov/system/ws/v11/ss/article/554400000177442?portalId=554400000001018&$lang=en-us&usertype=customer |
| `m21-1/M21-1_VIII.iii.9.A.txt` | M21-1, Part VIII, Subpart iii, Chapter 9, Section A - General Information on Exposure to Specific Environmental or Military Occupational Hazards (EMOHs) | 554400000202897 | 23 Dec 2025 | https://www.knowva.ebenefits.va.gov/system/ws/v11/ss/article/554400000202897?portalId=554400000001018&$lang=en-us&usertype=customer |
| `m21-5/M21-5_5.txt` | M21-5, Chapter 5 - Higher-Level Review (HLR) Procedures (note: this is the M21-5 Appeals and Reviews manual, not M21-1; the M21-1 table of contents has no higher-level review article and M21-1 cross-refers to this chapter) | 554400000141004 | 04 Nov 2026 | https://www.knowva.ebenefits.va.gov/system/ws/v11/ss/article/554400000141004?portalId=554400000001018&$lang=en-us&usertype=customer |

Browser-viewable form of an M21-1 article: `https://www.knowva.ebenefits.va.gov/system/templates/selfservice/va_ssnew/help/customer/locale/en-us/portal/554400000001018/content/<articleId>/`

## Verification

For every file, the alphanumeric character sequence of the saved body was compared by script against the tag-stripped source markup and matched exactly (apart from the omitted-image placeholders).
