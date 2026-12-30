# Excel Mode | ListCheck AI 1.1

Use Excel for Microsoft 365 on Windows with Power Query enabled. This route requires no Python or macros. The agent can provide the contents of `excel/ListCheck.pq.txt` and `excel/dashboard.txt` as plain text. Keep the workbook, source data and review notes in an approved location. The query reads local workbook tables. A Stamp contains personal data, even when the result columns are hidden.

## 1. Build four input tables

Start a new local XLSX for one event. Keep the original lists unchanged. For each table below, put the headers in row 1 of a separate sheet, select the headers and one blank row, press **Ctrl+T**, tick **My table has headers**, then use **Table Design → Table Name**. The table names and column spellings must match exactly. Sheet names can differ.

| Table name | Headers in order | Contents |
| --- | --- | --- |
| LC_Reg | ID, Name, Email, Organisation | Registrations |
| LC_Att | ID, Name, Email, Organisation | Check-ins, including every scan |
| LC_Options | Threshold, IDLength | One numeric row, normally 80 and 0 |
| LC_Review | Record, Person, Note | Leave the first data row empty until review |

Format all columns of LC_Reg, LC_Att and LC_Review as **Text before pasting**. Paste values only. Verify that the tables expand to include every row. Use one header per cell. For each source, map the columns yourself.

| Target | Possible source headings |
| --- | --- |
| ID | No. Matrik, Student ID, Participant ID |
| Name | Nama Penuh, Full Name |
| Email | Alamat E-mel, Email Address |
| Organisation | Organisasi, Company |

Keep all four headers even when a field is unavailable. Leave unavailable values blank. Ask the organiser to choose between competing columns. Keep other information such as scan times in the originals. Verify that cells contain text and that IDs such as 001 still have their zeros. Formatting a previously converted number cannot restore lost digits. Avoid opening CSV files in a way that converts IDs to numbers.

Set **Threshold** to a whole number from 1 to 100. Start with 80. **IDLength** of 0 accepts nonblank text IDs of varying lengths. A value of 1 to 128 requires exactly that many digits. Use 3 for the workshop example. The query excludes common placeholders such as a dash or a question mark from identity evidence.

## 2. Load the result

1. Choose **Data → Get Data → From Other Sources → Blank Query**. In the Power Query editor, open **Home → Advanced Editor**.
2. Replace all editor text with the complete M code in `excel/ListCheck.pq.txt`, excluding any Markdown fences. Choose **Done**. Name the query **ListCheck**.
3. Choose **Home → Close & Load To… → Table → New worksheet**. Click in the loaded table and set its **Table Name** to **LC_Result**. Wait for the refresh to finish. Check **Data → Queries & Connections** for errors.
4. Create a blank Dashboard sheet. Copy only the 19 tab-separated lines in `excel/dashboard.txt`. Select A1 with General formatting and paste. Labels occupy A1:A19 and formulas B1:B19. Format B14 as a percentage with two decimals. Widen A and B so every label and result is visible. Localised installations may need translated function names or the local formula separator.

Verify B2 and B3 against the two input tables. All-empty records are skipped. R1 and A1 refer to the first data positions in LC_Reg and LC_Att, excluding headers. Blank positions can create gaps. Keep the input order stable and filter the result table instead. The dashboard counts the entire result, including filtered rows.

## 3. Review and refresh

Filter LC_Result by **Pending**. Check Name, ID, Email, Organisation, Reason, Issue and Candidates together against the source records. Inspect each candidate's own candidates until you have all connected rows. A list ending in +N shows only the first 12 references. Investigate the remaining records before deciding. Leave uncertainty pending.

For every row in a verified group, paste the entire **Stamp** cell from LC_Result as a **value** into **Record** in LC_Review. Use one line per stamp. Enter a short event-unique **Person** label such as P01. Use the same label for the same individual across lists and repeated records. Assign distinct labels for different people, even if they share an email. Never reuse a label across unrelated groups. Add a short Note describing the evidence. Notes are for the organiser and do not change the calculation.

Do not paste the short Ref into Record. Avoid live formulas linking to a result row. Do not edit LC_Result directly. A stale stamp, repeated stamp or missing Person on a decision holds **all** results as Pending. Compare with the originals, remove invalid decisions and copy fresh stamps only after reverification. Recheck related decisions whenever inputs, ordering or options change. Use a new workbook for another event.

Choose **Data → Refresh All**, wait until all queries finish successfully, then check the dashboard. A failed refresh can leave old figures on screen. Correct the input or query error before relying on totals. Save a fresh copy once the review is complete.

## Workshop acceptance check

Use the two workshop CSV examples under tests, in their original order. Map only the four fields above. With Threshold 80 and IDLength 3, expect 7 registrations, 6 scans, 3 matched participants and 5 pending source rows across 2 groups. The provisional rate is 42.86%.

| Copy the Stamp for each Ref | Person for each row | Example evidence |
| --- | --- | --- |
| R2, A2 | P01 | Organiser verified Nur's spelling variation |
| R4, R5, A3 | P02 | Organiser verified both Sarah registrations and one scan |

Enter five separate decisions, then refresh. Expect 5 matches, 1 missing, 1 walk-in and 1 extra registration. B12 and B13 both show 6. B14 shows 83.33%. Jason's email still needs attention.

## Before sign-off

- B4 and B5 must agree. B16 and B17 must both be zero. B18 counts pending **rows**, not independent cases. B15 counts source rows with warnings. These can overlap matches. Review every warning separately.
- B12 and B19 exclude confirmed extras and include pending rows. B14 divides confirmed registered attendees by B12. It stays provisional while rows are pending and is blank without counted registrations. Walk-ins contribute to B13 only in the attendance calculation.
- Verify all Person labels and Extra rows, then check apparent absences and walk-ins for missed spelling variations. Resolve any discrepancy with an organiser. A matching email format cannot establish deliverability.
- Each list supports up to 1,000 nonempty rows. More than 100 rows sharing a candidate key stops the query. Investigate placeholder data or repeated values. Keep a single event together.
- Candidate searches cover exact IDs, plausible emails and normalised names, including reordered words. For names of 5–64 characters the query also compares forms with one character removed. Threshold 100 disables that expansion. The threshold screens these candidates only. Lowering it cannot recover arbitrary edits, nicknames or transliterations. Check those manually.
