# Data sources

## The dataset

**Hotel booking demand datasets**, by Nuno Antonio, Ana de Almeida and Luis Nunes. Published in *Data in Brief*, volume 22 (2019), pages 41 to 49. DOI: [10.1016/j.dib.2018.11.126](https://doi.org/10.1016/j.dib.2018.11.126). Open-access copy: [ISCTE repository](https://repositorio.iscte-iul.pt/handle/10071/16929).

The authors took the data from the booking systems of two real hotels in Portugal: a resort (called H1 in the paper, 40,060 bookings) and a city hotel (H2, 79,330 bookings). Each row is one booking with an arrival date between July 1, 2015 and August 31, 2017. The authors removed anything that could identify the hotels or the guests.

**Licence.** The article is open access. Copies of it link to the Creative Commons Attribution 4.0 licence (CC BY 4.0), which allows reuse with credit. Check the licence on the DOI page before publishing anything from this project to Tableau Public. Credit line for the dashboard: *Data: Antonio, Almeida & Nunes (2019), Hotel booking demand datasets, Data in Brief 22.*

## The file used

| Item | Value |
|---|---|
| File | `data/raw/hotels.csv` |
| Downloaded from | https://raw.githubusercontent.com/rfordatascience/tidytuesday/master/data/2020/2020-02-11/hotels.csv |
| Downloaded on | 2026-12-02 |
| Size | 16,855,599 bytes |
| SHA-256 checksum | `7c2ae42a7353905ea136e5c2287f17c92c5435826598bfbb8491c6f0c7b1fc06` |
| Rows | 119,390 bookings plus a header row |
| Columns | 32 |

This copy comes from TidyTuesday, a weekly public data project. It joins the paper's two files into one and adds a `hotel` column ("Resort Hotel" or "City Hotel"). The row counts match the paper exactly (40,060 and 79,330). The same file is also widely shared on Kaggle as "Hotel booking demand".

A checksum is a fingerprint of the file. `scripts/02_run_teradata.py` refuses to load a file whose checksum differs, so the results always come from this exact file.

## How to get it

1. Download the file from the link above.
2. Save it as `data/raw/hotels.csv`. Do not open and re-save it in Excel, which can change dates and number formats.
3. Run `python scripts/01_profile_raw_data.py`. The first lines of `reports/raw_data_profile.txt` should say the checksum matches.

## Where the data is processed

| Step | Tool | Why |
|---|---|---|
| Storage, cleaning, analysis | Teradata Vantage on ClearScape Analytics Experience (free sandbox at clearscape.teradata.com) | The target job uses Teradata. The sandbox is a real Teradata system, free for learning. |
| Profiling, answer key, validation | Python (pandas) | A second, separate calculation to check the SQL against |
| Dashboard | Tableau Desktop Public Edition (free) | Saves workbooks on your own computer. Publishing to Tableau Public makes them visible to everyone, so only publish with care. |

Tableau Desktop Public Edition cannot connect straight to Teradata (the paid edition can), so the SQL results leave Teradata as CSV files.

## Limits of the source

- Two hotels in one country. The findings describe these hotels, not the hotel industry.
- No hotel capacity, so no occupancy rate or RevPAR.
- No guest ID, so a guest cannot be followed across bookings.
- No booking ID, and 31,994 rows are exact copies of another row.
- The currency of ADR is not stated.
- Data ends in August 2017. It describes demand before the COVID-19 pandemic.
