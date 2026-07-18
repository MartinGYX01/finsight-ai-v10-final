# FinSight AI V10 — Start here

## Run the latest version

Open Terminal in this folder:

```bash
pip install -r requirements.txt
streamlit run app.py --server.port 8771
```

Then open:

```text
http://localhost:8771/?theme=system&lang=zh
```

## Quick acceptance check

1. Switch 中文 / EN and System / Light / Dark; the selected stock and period
   must remain unchanged.
2. Search `601`, `601138`, `工业富联`, `Foxconn Industrial Internet`, `腾讯`,
   `Apple`, `苹果`, `Maybank` and `1155.KL`.
3. Chinese A-share results must show the Chinese company name, six-digit code
   and Chinese exchange.
4. Generate `601138.SS`; the report must separate low balance-sheet risk from
   high market-price risk and show a prominent composite risk band.
5. The first report tab must show a one-sentence thesis, three priorities, four
   independent scores and evidence chains.
6. Financial trends must show periods and missing values as unavailable—not
   zero or `nan`.
7. Load peer comparison and verify the median row.
8. Risk must compare the stock with its market benchmark.
9. News must show source, date, category and headline-only disclosure.
10. Data & sources must show completeness, confidence, latest fiscal period,
    missing fields, providers, export and feedback.
11. Repeat at phone width: no overlapping controls or horizontal page overflow.

Run automated checks with:

```bash
python3 -m unittest discover -s tests -v
```

