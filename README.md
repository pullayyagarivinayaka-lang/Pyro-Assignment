# Pyro Internship Assignment - SS7 / Telecom Signalling

Author: Vinayaka

| File | What it is |
|---|---|
| `Pyro_Assignment_Vinayaka.pdf` | Answers to Parts A-E (diagrams, query results, code listings) |
| `assignment.sql` | Part C - MySQL 8 table, data and queries (Q8-Q12) |
| `assignment.py` | Part D - CSV analysis, chart, `decode_tbcd` / `encode_tbcd` |
| `ota_report_sample.csv` | Sample data from the assignment sheet |
| `ota_slots.png` | Bar chart written by `assignment.py` |
| `diagrams/` | Sequence diagrams (PNG) and Mermaid sources (`.mmd`) |

## Run it

```bash
pip install -r requirements.txt
python assignment.py            # prints tables, writes ota_slots.png, runs TBCD self-test
python assignment.py other.csv -o chart.png
```

MySQL 8:

```bash
mysql -u <user> -p <database> < assignment.sql
```

## Put it on GitHub

1. Create an empty repository on github.com (New repository; do not add a README there).
2. In this folder:

```bash
git init
git add .
git commit -m "Pyro internship assignment: SS7 answers, SQL and Python"
git branch -M main
git remote add origin https://github.com/<your-username>/<repo-name>.git
git push -u origin main
```

With the GitHub CLI instead: `gh repo create <repo-name> --public --source=. --push`.

Check the repository page afterwards and make sure the PDF, `.sql` and `.py` files are there.
