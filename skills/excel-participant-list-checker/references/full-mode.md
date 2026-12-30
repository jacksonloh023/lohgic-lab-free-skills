# Full Mode

Produce one new workbook per run for one event. Keep the two original lists and every previous report unchanged. Use only files and an execution environment authorised for participant data. The report contains the full source rows. Avoid reproducing contact details in chat.

## Establish the scope

1. Identify which file or sheet contains registrations (R), which contains attendance (A), and whether there is a previous ListCheck workbook to apply. Ask for missing roles. Do not mix sessions or infer a person's attendance from a different event.
2. For new lists, start with required name, unrestricted text IDs and a name threshold of 80. Check the event's actual rules with the organiser. For blank starter files use the two header-only CSVs in `templates/`. For custom sheets, field mappings or rules adapt `templates/event.json` as described in [the field guide](field-guide.md).
3. Use the bundled `scripts/listcheck.py` unchanged. It needs Python 3.10+ and the packages in `requirements.txt`. If the connector returns the script in parts, assemble every part in order in the agent's temporary execution area before running it. The commands below assume a local package root. Substitute the actual temporary script path when needed. The checker makes no network requests. If required capabilities are missing, return to automatic mode selection. Do not simulate results.

## Inspect and confirm

Run this with the actual paths. Omit the config flag for defaults. For a prior report, use `--review` instead of `--config` on both commands.

```sh
python scripts/listcheck.py registrations.xlsx checkins.csv --config event.json --inspect
```

Show the roles, source sheets, header rows, field mappings, counts, required fields, ID rule and threshold. Ask one combined question for any choices the organiser has not already confirmed. Resolve ambiguous headings with exact mappings. Use values-only copies for formula-driven input. Never invent missing zeros or silently pick the first of several possible columns.

## Create the report

```sh
python scripts/listcheck.py registrations.xlsx checkins.csv --config event.json --out Attendance-01.xlsx
```

Use a fresh destination each time. If the script stops, relay the specific correction needed. Do not guess results from a partial import. See [review rules](review-rules.md) for what qualifies as evidence.

- Compare the two input counts to the report. Check each side against the equations in [quality checks](quality-checks.md). Withhold an inconsistent result.
- Return the workbook and a short summary with matched, missing, walk-in, pending rows on each side, open cases, extra copies, issues and registered attendance. An open case makes the rate provisional. With zero registrations, report the rate as unavailable.
- Mention any skipped decisions or changed evidence. Point to Manual Review and Data Issues. An email warning can coexist with a correct match.

## Apply the organiser's review

The organiser edits Decision and Note in columns C and D on Manual Review, optionally adjusts Settings B6:B8, then saves a copy. Apply only the organiser’s explicit choices. A name score never confirms identity.

```sh
python scripts/listcheck.py registrations.xlsx checkins.csv --review Reviewed-01.xlsx --out Attendance-02.xlsx
```

Unresolved duplicates may reveal new cross-list choices on the next run. Stop and return those to the organiser. When complete, state both the registered attendance fraction and total confirmed headcount. Do not issue certificates, send messages, upload participant records to external services or alter source files.

For a demonstration or regression test, use only the synthetic fixtures in `tests/` and follow [quality checks](quality-checks.md).

## Optional interactive dashboard

When requested, use the [dashboard exporter](../scripts/dashboard.py) with the bundled [HTML template](../templates/dashboard.html.txt) to create a separate, offline view. Supply the newly generated Full Mode report. Use the original report from the same event as `--before` only when the organiser wants a comparison and both reports use identical source rows.

```sh
python scripts/dashboard.py Attendance-02.xlsx --before Attendance-01.xlsx --out Dashboard-02.html
```

For a single report omit `--before Attendance-01.xlsx`. If the connector delivers components separately, assemble the complete exporter and template in the authorised temporary area. Point `--template` at that bundled template. Use a fresh output filename for each export.

Open the HTML file locally in a browser with JavaScript enabled. Check that both the headcount and registered attendance agree with Excel. Search Participants by name, ID or row, filter by status and inspect Review for highlighted spelling differences. The dashboard displays a snapshot. Apply verified decisions in Manual Review, rerun Full Mode, then export again. If validation fails, return the checked workbook and explain the problem. Never bypass the checks.

The HTML embeds names, IDs, organisations and review results, including both snapshots when requested. Keep the file within the authorised audience. Do not publish it or send it to outside services.
