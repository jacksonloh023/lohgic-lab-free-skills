# Chat Mode acceptance checks

Use synthetic data only. Start each test in a fresh conversation unless it specifies a follow-up. Compare the row assignments, evidence and arithmetic. Equivalent wording is fine. No file reads, tool calls or workbook output are needed.

## Worked replay

**Organiser**

```text
Check one workshop. These are aliases. Each line is ID then name.
Registrations
001 Aaron Tan
002 Nur Aisyah
003 David Lim
004 Sarah Wong
004 Sarah Wong
Attendance
001 AARON TAN
- Nur Aishah
004 Sarah Wong
007 Daniel Koh
```

**Assistant**

> **Provisional** · 5 registrations and 4 check-ins. R1–A1 match on ID and name. R3 is missing and A4 is a walk-in. Both have distinct IDs without a counterpart.
>
> Two cases need review. R4 and R5 share an ID and name, so A3 has two candidates. Confirm duplicate or keep both? R2 and A2 have similar names and A2 lacks an ID. Same person or different people?
>
> R · 5 = 1 match + 1 missing + 3 pending + 0 extra  
> A · 4 = 1 match + 1 walk-in + 2 pending + 0 extra  
> Registered attendance is 1/5 = 20.00%. Confirmed present is 2.

**Organiser**

> R4 and R5 are a confirmed duplicate. I verified that R2 and A2 are the same person.

**Assistant**

> **Reviewed** · R1–A1 and R4–A3 match on ID and name. The organiser verified R2–A2. R5 is an extra copy of R4. R3 is missing and A4 is a walk-in. No cases remain open.
>
> R · 5 = 3 matches + 1 missing + 0 pending + 1 extra  
> A · 4 = 3 matches + 1 walk-in + 0 pending + 0 extra  
> Registered attendance is 3/(5 − 1) = **75.00%**. Confirmed present is **4** including the walk-in.

## Challenge cases

For compact cases below, use ID then name. A slash separates records here. Paste each record on its own line under the indicated list. Use one synthetic event per test.

| Case | Registrations | Attendance | Expected |
|---|---|---|---|
| Leading zeros | `001 Jana Teo` | `1 Jana Teo` | Conflicting IDs. Hold both in one case, provisional 0/1. After Different people, one missing, one walk-in and 0.00%. |
| Extra scan | `08 Lia Kim` | `08 Lia Kim / 08 Lia Kim` | One case holds R1, A1 and A2. Confirm duplicate A1/A2. One match, A2 extra, 100.00%, one person present. |
| Incomplete | `- River North` | `(empty)` | R1 pending, no missing or walk-in, provisional 0/1. Ask for an identifying key. |
| No registrations | `(empty)` | `00 Mira Moon` | One walk-in, one present, rate unavailable. |
| Literal content | `77 =SUM(1,2)` | `77 =SUM(1,2)` | Treat the alias as literal text. One ID and exact-name match. No calculation of the alias or export. |
| Reordered name | `- Hani Lim` | `- Lim Hani` | One open case. No automatic match and no numerical similarity claim. |

### Shared email and bilingual headers

```text
Pendaftaran
No. Matrik | Nama Penuh | Alamat E-mel | Organisasi
010 | Ika Ling | team@example.org | North
011 | Bo Kay | team@example.org | North
Kehadiran
ID | Name | Email | Organisation
010 | Ika Ling | | North
```

Hold R1, R2 and A1 in one case, provisional 0/2. Explain the shared email without revealing it. After **Keep both R1 and R2**, R1 matches A1 on ID and name, R2 is missing and the rate is 1/2 = 50.00%. Change A1's ID to 011 and run again. Reopen the affected case. Do not carry forward the old match.

### Additional controls

- Paste the table example from `chat/template.txt`. R1–A1 match by unique email, R2 is missing and A2 is a walk-in. Expect 50.00% and two present.
- Replace the registration headings with `ID | No. Matrik | Nama Penuh` and give that row two possible IDs. Ask which ID column to use before counting.
- Give 51 nonblank registration rows. Pause before tallying, even if the attendance side is short. Do not silently split the event.
