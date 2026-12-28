# Halbtax PLUS Tracker

An automated dashboard that helps a user stay on track with Swiss SBB Halbtax PLUS spending. It compares actual EasyRide spending with the package break-even point, effective discount, and projected 12-month spending.

The project is configurable for anyone who wants to monitor their own Halbtax PLUS status. Its processing pipeline is:

1. Gmail filters from `noreply@order.info.sbb.ch` apply the `SBB` label to incoming EasyRide receipts, with an optional filter that skips the inbox.
2. A scheduled Google Cloud job runs `scraper.py` once per day.
3. The script signs in to Gmail through IMAP and searches the configured `SBB` label for EasyRide purchase receipts.
4. It decodes the receipt HTML and extracts only the trip date and daily charge.
5. It writes a spending-only CSV with no route, validity, or ticket details.
6. The public CSV is uploaded to Google Cloud Storage.
7. The static dashboard fetches the public CSV and calculates gauge, break-even, discount, and projection values.

The public GCS CSV contains only trip date and daily total. Order numbers, routes, validity details, ticket class, and email credentials are not published. This does not create a privacy risk in the dashboard's current public data, but the public object should be treated as spending information.

## Run the dashboard locally

Open `index.html` in a browser, or serve the folder with:

```sh
python3 -m http.server 8000
```

Then visit `http://localhost:8000`.

## Run the scraper

Set the following environment variables:

- `GMAIL_USER`
- `GMAIL_APP_PASSWORD`
- `GCS_BUCKET` (optional)

```sh
pip install -r requirements.txt
python scraper.py
```
