# Quality checks

For other modes, use [Excel acceptance cases](../tests/excel-cases.md) and [Chat replays](../tests/chat-cases.md). The automated suite below checks Full Mode and routing. Run `python -S tests/test_routing.py` to simulate a Python environment with no third-party packages.

## Before handing over a report

- Compare each raw count against the selected table. Account for any blank or skipped rows. Check that text IDs such as 001 survived.
- Registration rows must equal matched + missing + pending registration rows + confirmed extra registrations.
- Attendance rows must equal matched + walk-ins + pending attendance rows + confirmed extra check-ins.
- Confirmed people present equal matched + walk-ins. Registered attendance equals matched divided by registration rows minus confirmed extra registrations, with the subtraction performed first. The denominator includes pending registrations until resolved.
- Keep the rate provisional while any case is open. Show no percentage when the denominator is zero. Never add issue counts or case counts to people.
- Check every warning and any stale decisions. Ensure each report is a new XLSX file and the two sources are unchanged.

## Worked replay

Run these commands from the extracted skill directory. Use new output names on subsequent attempts.

```sh
python scripts/listcheck.py tests/registration.csv tests/attendance.csv --config tests/workshop.json --inspect
python scripts/listcheck.py tests/registration.csv tests/attendance.csv --config tests/workshop.json --out First.xlsx
```

Expect 7 registrations, 6 scans, 3 confirmed matches, one missing registrant, one walk-in, two open cases covering 3 registration rows and 2 attendance rows, and a separate malformed email warning. The rate is provisionally 3/7.

For this fictional example only, suppose the organiser verified that the two spellings of Nur's name are one person and Sarah submitted twice. On Manual Review choose Same person for R3 and A3, and Confirm duplicate for R5 and R6. Add notes and save as Decisions.xlsx.

```sh
python scripts/listcheck.py tests/registration.csv tests/attendance.csv --review Decisions.xlsx --out Reviewed.xlsx
```

Expect 5 matches, 1 absent, 1 walk-in, 1 extra registration, 0 open cases, 6 people present and 83.33% registered attendance. Jason's email warning remains. Repeating with Reviewed.xlsx as input and a fresh output should reproduce all decisions and totals.

## Check the optional dashboard

```sh
python scripts/dashboard.py Reviewed.xlsx --before First.xlsx --out Workshop.html
```

Open Workshop.html locally. The reviewed view should show 83.33% and six people present. Select Before review and check for 42.86% and two open cases. Review should show the duplicate and the two spellings of Nur’s name. Return to After review. Search for Sarah on Participants and confirm that only one of the two rows counts as an attendee. Filter by Walk-in with an empty search and expect one result. Keep the original workbook files unchanged.

## Automated tests

Run on a local source checkout with the dependencies available. All generated data is synthetic.

```sh
python -m unittest discover -s tests -v
python tests/scale.py
```

The scale checks independently construct a 200 by 180 case and a 1,000 by 1,000 case. They open the saved reports, reconcile the status totals, and check every source row against its original value. Test timings depend on the machine. Check dropdown interaction on your Excel version before using a report for a live event.
