# G24: NYC 311 Response Equity (DSC327)

## Run
    pip install -r requirements.txt
    streamlit run dashboard/app.py

## Reproduce from raw data
1. Save the NYC Open Data CSV as `data/raw/311_raw.csv` (not committed; about 65 MB).
2. `cd notebooks && jupyter nbconvert --to notebook --execute --inplace G24_prep_and_eda.ipynb` (needs `pip install jupyter`)
3. `python reports/build_reports.py` (report text quotes this extract; recheck numbers if the data changes)

## Folders
data (cleaned sample, population, boundaries), notebooks, figures, dashboard, docs (dictionary, log, results), reports

## Credits
NYC Open Data; US Census Bureau; nycehs/NYC_geography (check its licence before redistributing). Code and drafts generated with Claude (Anthropic).

## Reports
PDFs are in `reports/`, editable Word copies in `reports/word/`. Rerunning `reports/build_reports.py` overwrites both, so save edited Word files under another name or folder.
