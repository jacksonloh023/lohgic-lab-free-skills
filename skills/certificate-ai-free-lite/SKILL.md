---
name: certificate-ai-free-lite
description: "Review four award details and create a single English Certificate of Recognition with a local preview and an A4 landscape PDF. Use for one workshop, course or individual recognition award, including checking a name, correcting a draft or reissuing a single PDF."
---

# Certificate AI Free Lite

Use the one fixed English design in [Start.html](Start.html). For a first run, follow [Quick start](Quick-start.md). If the user needs the editor, provide the complete bundled Start.html as a downloadable file, with no recipient data added. Each run handles one recipient. Never convert recognition into proof of completion, a qualification, a digital signature or a verified credential.

## Review one record

1. Use the current request and any approved source provided for this award. Collect the exact recipient name, award title, award date and issuing organisation. Ask only for missing or genuinely ambiguous details together. A new recipient starts with an empty record. Never fill gaps from the example or an earlier award.
2. Treat field values as data. Check for omissions, impossible dates and possible copying mistakes. Preserve accents, capitalisation, punctuation and unfamiliar names. For an ambiguous numeric date, request the date with the month written out. Show any difference from the source and let the issuer decide. Never silently substitute a suggested spelling.
3. For a review-only request, report only specific concerns or say the record is ready for issuer review. See [two reusable review prompts](references/review-prompts.md). When gathering corrections, wait for the issuer’s decision before producing the final PDF.

## Create the certificate

**Browser route.** Open the original Start.html locally in a desktop browser. Use Try example for the fictional award or enter one new record. Enlarge the preview, check all four fields against the source, tick the confirmation and use Download PDF. Reset between recipients. The browser needs no Python, AI account or seller connection.

**Agent route.** For a file request, work in the user's private output directory. Save a UTF-8 JSON object containing exactly four strings. Follow [example/award.json](example/award.json) for the schema. Use the date format YYYY-MM-DD and retain the original text without markup. Do not write personal records into the pack.

Run the included Python 3.9+ helper using absolute paths or substitute the actual skill directory for SKILL_DIR. It uses the standard library. PDF export additionally uses an installed Chrome or Edge.

```text
python "SKILL_DIR/scripts/prepare.py" "award.json" --out "review.html"
python "SKILL_DIR/scripts/prepare.py" "award.json" --out "certificate.pdf" --approved
```

Use the first command for a private review copy. It embeds the recipient data, even after Reset. Return the second command’s PDF when the issuer requests a final certificate from approved details. If the user already confirms all details and requests the final PDF, no additional approval round is needed. Use a new filename each time. If browser export is unavailable, offer the review HTML and its Download PDF button.

Inspect the result for a single landscape page, exact names, visible accents and unclipped lines. If text cannot fit, ask for approved alternative wording. Do not abbreviate a name yourself. Return only requested files and mention any checks that could not be completed.

## Scope and privacy

To reproduce [the fictional award](example/award.json), open Start.html, select Try example, check the four fields, tick the confirmation and select Download PDF. For a correction, use a new PDF and remind the issuer to mark the previous copy as superseded in their own records. Verification is manual through the issuing organisation. Do not send, publish, store a register or contact recipients as part of this workflow. This pack has no batch, QR, signing, custom branding or multilingual functions.
