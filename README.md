# Molly Tea | TikTok campaign warehouse

How can a campaign report show **6,000 orders when only 200 were placed**? This independent Python and SQLite project reproduces a join error and fixes it by aligning video, transaction and survey data at the campaign-day level.

The Pink Guava scenario uses synthetic exports. No real customer data, private platform data or API credentials are included. See the [example report](example_report.csv).

## Reproduce the result

Use Python 3.11+ with SQLite from the repository root. No third-party packages required.

```bash
python lab.py 7
python lab.py 1
python lab.py 2
python lab.py 3
python lab.py 4
python lab.py 5
```

Step 7 runs isolated tests. Steps 1–5 generate CSV and JSONL inputs, validate the load, demonstrate the bad join, publish data/report.csv and replay late refunds. Step 6 opens a SQL console. Windows users can run START.cmd with Python on PATH.

## June 2, paired-drink campaign

| Metric | Direct join | Correct report |
|---|---:|---:|
| Daily views | 9,000,000 | 3,000 |
| Orders | 6,000 | 200 |
| Gross sales | $36,000 | $1,800 |

Each of 300 item lines matches 20 anonymous responses. Counting distinct orders repairs only one metric. The [SQL model](model.sql) calculates daily view increments with LAG, rolls up order lines and refunds independently, then combines sources at one row per campaign and day.

Of 180 orders containing at least one featured drink, 100 contain both (55.56%). Separately, 12 of 20 respondents prefer the pair (60%). Anonymous respondents are never linked to buyers. Code-tagged sales cannot establish causal lift.

## Validation

[The pipeline](lab.py) checks snapshot gaps, falling counters, unknown codes, split orders, orphan refunds and net sales reconciliation. Two partial refunds of $3 each reduce June 2 net sales to $1,794. Replaying the full refund export leaves all 14 campaign-day rows unchanged.

Try this in step 6.

```sql
SELECT * FROM report WHERE day='2026-06-02' AND campaign='pair';
```

Money is stored in cents. Refunds restate the sale date. The lab assumes complete exports and aligned local dates. An incremental feed would need refund-ID upserts and a policy for rebuilding affected days.
