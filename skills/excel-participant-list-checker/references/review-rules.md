# Working through a review

## How evidence is used

1. Build comparison copies of names and organisations. Standardise Unicode, case and whitespace. Compare IDs as text. Only syntactically valid emails are used for email matches. The syntax check cannot verify ownership or delivery.
2. Group potential repeats within each list. Identical rows, shared IDs, shared valid emails and similar names can connect several records. The Duplicates sheet explains the group. Nothing is silently deleted.
3. Compare the remaining records across the two lists. An unopposed valid ID must agree with the name or valid email. A unique valid email can anchor a match when at least one ID is absent. Inconsistent names, organisations, valid emails, different IDs or IDs that fail the rule prevent an automatic match. Malformed emails are separate data issues.
4. For name suggestions, take the higher RapidFuzz ratio of normalised names and alphabetically sorted name tokens. The unrounded score decides whether to suggest. The sheet rounds it for display. A reordered name can score 100. No name score establishes identity.
5. An isolated row needs a usable ID or valid email to count as Missing or Unregistered. A name alone stays pending until the organiser supplies identifying evidence. Replace placeholder data such as N/A with actual details or blanks in an approved input copy.
6. Similarity can miss some spelling changes, nicknames or transliterations. Inspect both one-sided lists before acting on the report.

## Decisions in Manual Review

Use the source references to check the evidence. R5 means row 5 of registrations. A8 means row 8 of check-ins. The same case ID can group multiple links. Use the dropdown in column C. Add a short factual note in D without adding sensitive details.

| Kind | Choice | What happens after rerunning |
|---|---|---|
| Any | Pending | Leave the judgement open. The rate stays provisional while cases remain. |
| Duplicate | Confirm duplicate | Count the earliest row once and retain all original copies in the report. |
| Duplicate | Keep both | Treat the two rows as distinct people. This may reveal competing cross-list pairs. |
| Pair | Same person | Confirm one registration and one check-in. Other open candidates for either participant are excluded. |
| Pair | Different people | Reject this pairing. Other candidates can remain open. |
| Incomplete | Pending | Verify the missing information and provide a corrected input copy. |

Resolve within-list repeats first. Save the workbook as XLSX. Run again with both original lists and this saved workbook as the review input. Conflicting decisions stop the run. New choices may appear. Review again as needed.

## What survives a rerun

The script keys a decision to its row references, the event, column mappings, headers, source sheets and values of the connected records. Reordering source rows or changing related evidence can invalidate a choice. Cases that still have the same two references reopen for review when the source values change. A removed record cannot be paired. Check messages in Settings for prior entries that could not be carried forward. Retain each reviewed snapshot.

Only edit Decision, Note and Settings B6:B8. Keep the hidden tracking column with its row when sorting. The checker reads the supplied sources again. Editing the report's source copies cannot correct them. The workbook contains no macros and is a snapshot. Saving a choice in Excel alone does not recalculate the dashboard.
