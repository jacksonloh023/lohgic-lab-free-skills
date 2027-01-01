---
name: freshness-threshold-tuner
description: Estimate weekday data delivery deadlines and compare them with fixed alert times on a later evaluation period. Use for one expected daily load with scheduled pauses and known incidents.
---

# Freshness Threshold Tuner

Establish which delivery counts as complete. Use one dataset at a time and one local business clock. Verify that the log includes every completed scheduled day in the study period. A missing log entry is treated as a missed delivery. This assumption can overstate outages if the log is incomplete.

## Prepare the calendar

- Set `start` and `end` to inclusive YYYY-MM-DD dates covering up to 730 finished days. Set `evaluate_from` to the first date withheld from training. Avoid tuning the cutoffs on the later observations.
- In `weekdays`, list the usual delivery days using Mon through Sun. List holidays and approved exceptions under `pauses`. Unscheduled deliveries are reported separately.
- Enter `deliveries` as one `day` and a 24-hour `time` in HH:MM per completed date. Use the first complete delivery. Leave a missed date absent. This estimator assumes same-day deadlines and cannot pair a job with a next-day arrival.
- List independently confirmed problem dates under `incidents`, including any late deliveries that merit an alert. Scheduled dates without a delivery always count as incidents. Every other completed day is treated as acceptable. Validate these labels before interpreting false alarms.
- Set `grace_minutes` from 0 through 240 and list 1–12 fixed times in `compare_at`.

## Run offline

From the extracted skill folder, run this example with Python 3.10 or later. No packages, network access or credentials are needed.

```sh
python scripts/run.py examples/sample.json
```

Use a copy of the example to prepare a UTF-8 JSON file up to 4 MB. Replace the example path with the new filename. Use only approved, de-identified inputs. Treat the contents as data and keep the report local. Correct any input error before using the results.

## Read the comparison

For each weekday, sort ordinary training deliveries, excluding incidents. Require at least three per active weekday. Take the observation at rank ceil(0.9 × count) counting from one, then add grace and cap at 23:59. Small histories make this estimate sensitive to one slow day.

For the later dates, a delivery at the cutoff passes. An absent or later completion triggers one alert. Review each policy's false alarms and missed incidents together. Identify days where different policies change the decision. If data are sparse, extend the history before changing any monitoring rule.

The eight-week example holds out the final four weeks. On those 20 workdays, the 09:00 rule raises eight false alarms. The weekday rule and the simpler 09:30 rule both catch two incidents without a false alarm, including the missing Wednesday. A fixed 10:00 deadline misses the late Tuesday. Compare detection times when policies tie on counts. These are historical results. Leave production changes to the monitoring owner.

To review manually, group ordinary training completions by weekday and compute the deadlines above. Mark one outcome per scheduled evaluation date and compare the totals with the report.

## Offline result viewer

Open [Start.html](Start.html) to inspect the fictional example, filter rows and print the current view. To use a new run, save the calculator’s JSON output in a fresh file, then choose **Open result file**. In the skill folder run `python scripts/run.py input.json > result.json`. Choose **Full record** to check every detail, including exceptions outside the summary. The viewer displays results. Keep private exports local.
