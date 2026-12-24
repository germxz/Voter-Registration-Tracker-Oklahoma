# Oklahoma Voter Registration Tracker

This project downloads Oklahoma voter-registration PDFs, extracts county registration totals, stores the results in a CSV file, and displays the data in a Streamlit dashboard.

# Questions:

Who grew fastest?
What changed month to month?
Which counties are growing fastest?
Write a plain-English takeaway on the page

## Project files

| File                     | Purpose                                                                                                                 |
| ------------------------ | ----------------------------------------------------------------------------------------------------------------------- |
| `pull_records.py`        | Downloads monthly PDFs, extracts county data, writes `voter_registration.csv`, and prints statewide totals and a chart. |
| `app.py`                 | Loads `voter_registration.csv` and runs the Streamlit dashboard.                                                        |
| `voter_registration.csv` | Processed county-level registration data used by the dashboard.                                                         |
| `requirements.txt`       | Python dependencies used by the project.                                                                                |
| `pdfs/`                  | Downloaded monthly Oklahoma voter-registration PDFs.                                                                    |

## Setup

Run these commands from the project directory:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

## Create or update the data

Run:

```powershell
python pull_records.py
```

The script does the following:

1. Downloads the 2026 Oklahoma voter-registration archive page.
2. Finds links containing `vrstats-county`.
3. Downloads PDFs that are not already in `pdfs/`.
4. Reads each PDF with `pdfplumber`.
5. Extracts county names and party totals.
6. Writes the combined records to `voter_registration.csv`.
7. Sums the counties for each month.
8. Prints statewide totals and registration change information.
9. Opens a percentage-change chart.

Running the script again does not redownload PDFs that already exist in `pdfs/`.

## Run the dashboard

After creating `voter_registration.csv`, run:

```powershell
streamlit run app.py
```

The dashboard provides:

- A reporting-period range selector.
- Optional county filters.
- Statewide or selected-county totals.
- Registration totals by party.
- A county ranking.
- A county detail table.
- A download button for the filtered data.

Leaving the county filter empty shows statewide totals.

## How `pull_records.py` works

### 1. Find the PDF links

The script sends a request to the Oklahoma voter-registration archive page and uses Beautiful Soup to search the HTML for `<a>` elements.

An `<a>` link is included when its `href` contains `vrstats-county`. Relative links beginning with `/` are converted into full Oklahoma government URLs.

### 2. Download the PDFs

The script creates `pdfs/` if it does not exist.

It derives each local filename from the last part of the PDF URL. For example:

```text
2026-08-31_vrstats-county.pdf
```

If this file already exists, the script skips it. Otherwise, it downloads the PDF with `requests` and writes it in binary mode.

### 3. Extract text from a PDF

`pdfplumber.open()` opens a PDF. The script loops through all pages and calls `extract_text()` for each page.

Text is divided into lines and then split on whitespace:

```python
parts = line.split()
```

A county line is expected to:

- Contain at least seven pieces.
- Begin with a numeric county number.

The final five pieces are converted from strings to integers:

```python
numbers = [int(p.replace(",", "")) for p in parts[-5:]]
```

Commas are removed before conversion, so `17,435` becomes `17435`.

The script interprets the five values as:

1. Republican
2. Democrat
3. Libertarian
4. Independent
5. Total

The county name is reconstructed from the pieces between the county number and the five totals.

### 4. Handle party-column order

Some PDFs may display party columns in a different order.

When the script finds a line beginning with `County`, it reads the party names from that header. It ignores `County`, `Total`, and parenthesized labels.

For example, a header may produce:

```python
["libertarian", "republican", "democrat", "independent"]
```

The script pairs these names with the first four extracted numbers:

```python
for party, number in zip(parties, numbers[:4]):
    row[party] = number
```

This prevents party totals from being assigned to the wrong columns.

### 5. Create the CSV

The script sorts the PDF filenames, reads each file, and adds a row for every county.

Each row contains:

| Column        | Description                                          |
| ------------- | ---------------------------------------------------- |
| `month`       | Month from the PDF filename, in `YYYY-MM-DD` format. |
| `county`      | County name.                                         |
| `republican`  | Republican registration count.                       |
| `democrat`    | Democrat registration count.                         |
| `libertarian` | Libertarian registration count.                      |
| `independent` | Independent registration count.                      |
| `total`       | Total county registration count.                     |

Pandas converts the complete row list into a DataFrame and writes it with:

```python
df.to_csv("voter_registration.csv", index=False)
```

## How `app.py` works

### Load and validate data

`app.py` loads `voter_registration.csv` relative to the script's own location.

Before displaying data, it checks for these required columns:

```text
month
county
republican
democrat
libertarian
independent
total
```

It converts the month column into pandas dates, normalizes county names to uppercase, and converts numeric columns to numbers. Invalid or missing values are removed.

The dashboard stops with an error if the CSV is missing or contains no valid records.

### Apply filters

The sidebar provides:

- A start and end month.
- A list of county names.

If no counties are selected, `geography` contains all rows and statewide totals are used. If counties are selected, only matching county rows are included.

The reporting-period filter keeps only rows between the selected start and end months.

### Calculate dashboard totals

After filtering, the app groups rows by month and sums:

- Republican registrations.
- Democrat registrations.
- Libertarian registrations.
- Independent registrations.
- Total registrations.

The dashboard then displays:

- Latest total registrations.
- Change from the previous month.
- Number of counties included.
- Number of monthly snapshots.
- Registration totals by party.
- Top counties for the latest month.
- A detailed county table.

The download button exports the currently filtered rows to `voter_registration_filtered.csv`.
