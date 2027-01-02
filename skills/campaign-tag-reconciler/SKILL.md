---
name: campaign-tag-reconciler
description: Reconcile UTM campaign spellings in traffic exports against an approved campaign register. Use when reporting visits by offer while keeping unknown labels, separate campaigns and raw spellings traceable.
---

# Campaign Tag Reconciler

Start from the campaign owner’s approved mapping and one traffic export. Use a copy. Extract only source, medium and campaign values from the link register. Remove personal values, tokens, query strings and full URLs. Keep the original links unchanged.

## Prepare a local JSON file

Follow [the sample](examples/sample.json). Use Python 3.10 or newer. The local processor has no account connection.

- `register` contains 1 to 5,000 rows with `offer`, `source`, `medium` and `campaign`. Use one row for each approved spelling and channel. A stable offer code may own several spellings. A spelling assigned to two different offers in the same channel is ambiguous. Remove repeated identical register entries.
- `traffic` contains up to 15,000 rows with unique `row` codes, `source`, `medium`, `campaign` and `visits`. Each count is a whole number from zero to ten billion. Use disjoint rows from the same reporting window and a consistent visit definition.
- Codes start with an ASCII letter or digit and use up to 48 letters, digits, dots, underscores or hyphens. Tags retain their exact case and spacing. Each needs 1 to 100 printable characters and cannot contain an email sign, URL scheme or query delimiters. Limit the input to 8 MB.

## Reconcile and review

Run `python scripts/run.py examples/sample.json` or substitute your export. Check the following before using the result.

1. Match the exact triple of source, medium and campaign. Only a single approved owner earns a match. Group visits by source, medium and owner. The spelling breakdown preserves the raw campaign values, traffic row IDs and visits.
2. Review `unresolved`. Ambiguous means multiple exact owners. Possible spelling means the same channel has a similar label after Unicode normalisation, case folding and removal of common separators. Unknown means no such suggestion exists. Candidate lists show up to ten IDs and the full candidate count. A suggestion never moves traffic.
3. Add matched and held visits and compare with raw visits. A zero difference confirms the arithmetic. It cannot verify the register or deduplicate sessions across overlapping exports. Ask the campaign owner about unresolved rows and rerun only after updating a copy of the register.

The fictional example reconciles 235 visits. Tea-Apr combines Spring with 42 and spring with 18. Starter and starter belong to separate offers. Of the total, 211 visits have a unique match and 24 still need a decision.

## Offline result viewer

Open [Start.html](Start.html) to inspect the fictional example, filter rows and print the current view. To use a new run, save the calculator’s JSON output in a fresh file, then choose **Open result file**. In the skill folder run `python scripts/run.py input.json > result.json`. Choose **Full record** to check every detail, including exceptions outside the summary. Keep private exports local. The viewer accepts results up to 32 MB. If the report is larger, use a text editor or review a smaller input. On Windows PowerShell, the redirected file may be UTF-16. The viewer accepts UTF-16 LE with a byte order mark or UTF-8.
