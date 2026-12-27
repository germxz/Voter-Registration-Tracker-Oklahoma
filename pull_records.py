import matplotlib.pyplot as plt
import requests
from bs4 import BeautifulSoup
import os
from importlib import import_module



print("process initiated")
pdfplumber = import_module("pdfplumber")
import pandas as pd

url = "https://oklahoma.gov/elections/voter-registration/voter-registration-statistics/voter-registration-statistics-archive/2026-month-end-voter-registration-statistics.html"

page = requests.get(url)
soup = BeautifulSoup(page.text, "html.parser")

print("extracting documents")

pdf_links = []
for link in soup.find_all("a"):
    href = link.get("href", "")
    if "vrstats-county" in href:
        pdf_links.append("https://oklahoma.gov" + href if href.startswith("/") else href)

for pdf in pdf_links:
    print(pdf)

pdf_files = os.listdir("pdfs")
print(len(pdf_files), "PDF files")

#DOWNLOAD

# folder to hold the PDFs
os.makedirs("pdfs", exist_ok=True)

for pdf in pdf_links:
    # use the file name from the link, like 2026-08-31_vrstats-county.pdf
    filename = os.path.join("pdfs", pdf.split("/")[-1])

    # idempotency
    if os.path.exists(filename):
        print("already have", filename)
        continue

    # download and save the PDF
    response = requests.get(pdf)
    with open(filename, "wb") as f:
        f.write(response.content)
    print("saved", filename)


#TRANSFORM
# test on the August file first
test_file = "pdfs/2026-08-31_vrstats-county.pdf"

# open the PDF file
with pdfplumber.open(test_file) as pdf:
    first_page = pdf.pages[0]
    text = first_page.extract_text()    # pull out all the text on that page as one big string
    for line in text.split("\n")[:15]:  # split the string into lines and print the first 15
        print(line)

rows = []

with pdfplumber.open(test_file) as pdf:
    # loop through every page this time, not just the first
    for page in pdf.pages:
        text = page.extract_text()

        for line in text.split("\n"):
            # split the line into pieces wherever there's a space
            parts = line.split()

            # only keep lines that start with a 2-digit county number
            if len(parts) >= 7 and parts[0].isdigit():
                # remove commas so "17,435" becomes the number 17435
                numbers = [int(p.replace(",", "")) for p in parts[-5:]]

                rows.append({
                    "county": " ".join(parts[1:-5]),  # glue name pieces back together
                    "republican": numbers[0],
                    "democrat": numbers[1],
                    "libertarian": numbers[2],
                    "independent": numbers[3],
                    "total": numbers[4],
                })

print(len(rows), "counties found")
print(rows[:3])

# SAVE TO CSV 

rows = []

for filename in sorted(os.listdir("pdfs")):
    month = filename[:10]

    with pdfplumber.open(os.path.join("pdfs", filename)) as pdf:
        parties = []  # will hold the column order for THIS file

        for page in pdf.pages:
            for line in page.extract_text().split("\n"):
                parts = line.split()

                # find the header line and read the party order from it
                if line.startswith("County"):
                    # keep only the party names: skip "County", "Total", and "(1)" style labels
                    parties = [p.lower() for p in parts if p not in ("County", "Total") and not p.startswith("(")]
                    # parties is now something like ['libertarian', 'republican', 'democrat', 'independent']

                elif len(parts) >= 7 and parts[0].isdigit():
                    numbers = [int(p.replace(",", "")) for p in parts[-5:]]

                    row = {"month": month, "county": " ".join(parts[1:-5])}

                    # pair each party name with its number, in the order this PDF uses
                    for party, number in zip(parties, numbers[:4]):
                        row[party] = number

                    row["total"] = numbers[4]
                    rows.append(row)

df = pd.DataFrame(rows)
df.to_csv("voter_registration.csv", index=False)
print(df.shape)  # (rows, columns)



# group rows by month, then add up each party column
statewide = df.groupby("month")[["republican", "democrat", "libertarian", "independent", "total"]].sum()

print(statewide)

# percent change since January:
pct_change = (statewide / statewide.iloc[0] - 1) * 100

pct_change[["republican", "democrat", "independent", "total"]].plot(marker="o")

plt.title("% Change in Voter Registration Since January 2026")
plt.xlabel("Month")
plt.ylabel("% change")
plt.axhline(0, color="gray", linewidth=1)
plt.xticks(rotation=45)
plt.tight_layout()
plt.show()

# look at one county across all months to see where numbers jump
print(df[df["county"] == "ADAIR"])

# compare the header line of June vs July
#for name in ["2026-06-30-vrstats-county.pdf", "2026-07-31_vrstats-county.pdf"]:
#    with pdfplumber.open(os.path.join("pdfs", name)) as pdf:
#        lines = pdf.pages[0].extract_text().split("\n")
#        print(name)
#        print(lines[:5])  # first 5 lines show the headers