# Excel Mode acceptance tests

Use a disposable workbook. Follow [the setup guide](../excel/setup.md). Check that **Data → Refresh All** completes each time. Do not reuse live participant information for testing.

## Workshop replay

1. Use the two CSV fixtures in this folder. Map each to the four standard text columns. Keep the row order. Omit Scan time. Set Threshold to 80 and IDLength to 3.
2. Refresh. Expect 7 registration rows, 6 check-ins, 3 matches, 1 missing, 1 walk-in, 3 pending registrations and 2 pending check-ins. The dashboard is provisional at 42.86%. R6 still has an email issue. Verify that R1 displays ID 001.
3. Copy the full Stamp values for R2 and A2 into the Review table as two records. Give both the Person label P01. Add R4, R5 and A3 as three separate records labelled P02. These decisions apply only to this fictional example.
4. Refresh. Expect 5 matches, 1 extra registration, 1 missing, 1 walk-in, 0 pending, 6 people present, 83.33% registered attendance and 1 warning.
5. In the disposable registration table, change R2's name and refresh. The original review stamp is stale. All rows must be held pending. Restore the name and refresh. Expect the reviewed totals again.

## Mixed evidence

Clear both input tables and the contents of the review table. Set IDLength to 0. Use text for IDs. Leave unused fields blank.

| Registration ID | Name | Email | Check-in ID | Name | Email |
|---|---|---|---|---|---|
| 001 | Jana Teo | | 1 | Jana Teo | |
| 4 | Hana | group@example.org | 4 | Hana | |
| 7 | Seth | group@example.org | | Mei Ling Wong | |
| 8 | Wong Mei Ling | | | SOFIA | s@example.org |
| 17 | Sofia | s@example.org | 29 | Delia | |
| 29 | Delia | | 29 | Delia | |

The only automatic match is R5 with A4, by unique email. Hold conflicting IDs, the shared email group, the reordered name and repeated scans. Expect 5 pending rows per side. Verify R6, A5 and A6 as the same person with one label. Expect 2 matches, 1 extra check-in and 4 pending registrations plus 3 pending check-ins. Check both reconciliation gaps are zero.

## Empty inputs and scale

- Clear all inputs and decisions. A single check-in with ID 5 and alias Asha gives one walk-in and a blank registered attendance rate.
- Clear the check-in too. Expect no records and a blank rate.
- For a scale exercise, use 1,000 different nonsequential aliases with no similar names. Give each a distinct four-digit text ID, then repeat the same records on the other side. Use IDLength 4. Expect 1,000 matched people and 2,000 matched rows in Results.
