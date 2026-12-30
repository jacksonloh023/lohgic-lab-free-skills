# File and field guide

## Setup

Use an approved Python 3.10+ environment with the four packages in `requirements.txt`. If you maintain your own Python environment, install them there with `python -m pip install -r requirements.txt` before using participant records. The checker only reads local files. No external verification or Agensi tool credits are needed. Whether your AI host processes attachments remotely depends on the host.

Use the two blank templates to collect one row per registration or check-in. The registration template uses Malay headings and the check-in template uses English. Either list can use either language or a mixture. Keep IDs as text when importing or exporting. Opening CSVs directly in a spreadsheet program can convert 001 to 1.

## Input contract

- Provide two tables for one event. A single XLSX file is fine with different sheets selected. For several events, run separately.
- Use XLSX or UTF-8 CSV with comma, semicolon or tab separators. Select a header row with unique, nonempty labels. Put one record on each subsequent row. Completely blank rows are skipped. CSV row numbers refer to logical records, including the header. A header-only list represents zero people.
- Provide values-only data. Formulas and Excel error cells in selected tables stop the import. Export a separate values-only copy. Keep the original. Remove total rows, repeated table headings and unrelated columns in the export.
- Each list can have up to 1,000 nonempty records and 100 columns. File limit 32 MiB each, 128 MiB expanded XLSX. A run with more than 12,000 candidate links stops for review of the source data and threshold.
- The workbook preserves source values as text, including unmapped fields and row references. It does not reproduce source formatting. Numeric IDs trigger warnings. A stored number 1 displayed by Excel as 001 is still 1. Obtain the intended text ID from the organiser.

## Field mappings

| Field | Examples |
|---|---|
| name | Name, Full name, Participant name, Nama Penuh, Nama Peserta |
| id | ID, Participant ID, Student ID, No. Matrik, Nombor Matrik |
| email | Email, Email Address, Alamat E-mel, E-mel |
| org | Organisation, Organization, Company, Organisasi, Syarikat |

Heading matching ignores spacing, punctuation and case. If two headings represent the same field, choose one explicitly. Provide only the overrides needed. An empty string skips an optional field. A required field needs a mapped column in both lists. Blank cells within that column are logged as errors. Every table needs at least one identity column.

## Example override

This configuration selects an Excel tab, chooses a contact column and maps a custom CSV heading. Use only headings that actually exist in the supplied files.

```json
{
  "event": "Student briefing",
  "required": ["name", "org"],
  "id_pattern": "digits:3",
  "threshold": 80,
  "R": {
    "sheet": "Signups",
    "header_row": 2,
    "mapping": {"email": "Student email"}
  },
  "A": {
    "header_row": 1,
    "mapping": {"id": "Badge number"}
  }
}
```

ID rules are `any`, `digits`, `alnum`, `digits:N` and `alnum:N`. The last two set an exact length of 1 to 128 ASCII characters. ID comparison trims surrounding spaces, preserves case and leading zeros. Choose an integer name threshold from 1 to 100. The default is 80. It controls suggestions only.

For a rerun, Settings B6 holds the comma-separated required fields, B7 the ID rule, and B8 the threshold. Use a new configuration and fresh review if you change the event, column mappings, or source sheets.
