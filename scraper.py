import csv
import email
from email.header import decode_header
import imaplib
import os
import re
from bs4 import BeautifulSoup


def fetch_easyride_trips(
    username: str,
    password: str,
    label: str = "SBB",
    output_file: str = "easyride_trips.csv",
):
  """Connects to Gmail, parses SBB EasyRide receipts in the given label, and saves to CSV."""
  print(f"[*] Connecting to Gmail as {username}...")

  with imaplib.IMAP4_SSL("imap.gmail.com") as mail:
    mail.login(username, password.replace(" ", ""))

    # Select the Gmail label (readonly=True keeps unread emails untouched)
    status, _ = mail.select(f'"{label}"', readonly=True)
    if status != "OK":
      raise RuntimeError(f"Could not open Gmail label '{label}'.")

    # Search for EasyRide receipts inside that label
    status, messages = mail.search(None, '(SUBJECT "EasyRide Kaufquittung")')
    if status != "OK":
      raise RuntimeError("Email search failed.")

    email_ids = messages[0].split()
    print(f"[+] Found {len(email_ids)} EasyRide emails in '{label}'.")

    all_trips = []
    for e_id in email_ids:
      _, msg_data = mail.fetch(e_id, "(RFC822)")
      raw_email = msg_data[0][1]
      msg = email.message_from_bytes(raw_email)

      subject = decode_subject(msg.get("Subject", ""))
      html = get_html_body(msg)

      if html:
        trips = parse_receipt_html(html, subject)
        all_trips.extend(trips)

  if not all_trips:
    print("[-] No trips extracted.")
    return

  # Sort chronologically (DD.MM.YYYY -> YYYY-MM-DD)
  all_trips.sort(key=lambda t: t["date"].split(".")[::-1])
  save_to_csv(all_trips, output_file)


def decode_subject(raw_subject: str) -> str:
  """Decodes MIME-encoded email subjects into plain text."""
  parts = decode_header(raw_subject)
  return "".join(
      text.decode(enc or "utf-8", errors="ignore")
      if isinstance(text, bytes)
      else text
      for text, enc in parts
  )


def get_html_body(msg) -> str | None:
  """Extracts the HTML content from an email message."""
  parts = msg.walk() if msg.is_multipart() else [msg]
  for part in parts:
    if part.get_content_type() == "text/html":
      charset = part.get_content_charset() or "utf-8"
      return part.get_payload(decode=True).decode(charset, errors="ignore")
  return None


def parse_receipt_html(html: str, subject: str = "") -> list[dict]:
  """Extracts only spending metadata from an SBB EasyRide HTML receipt."""
  soup = BeautifulSoup(html, "html.parser")

  # Collect text from the innermost table cells
  cells = [
      " ".join(td.get_text().split())
      for td in soup.find_all("td")
      if not td.find(["table", "td"]) and td.get_text(strip=True)
  ]
  full_text = " ".join(cells)

  # 1. Daily total (grab the CHF amount from the top 'Belastung' section)
  header_text = re.split(r"Ihre Fahrt", full_text, maxsplit=1)[0]
  price_match = re.search(r"CHF\s+(\d+\.\d{2})", header_text)
  daily_total = float(price_match.group(1)) if price_match else 0.0

  # 2. Trip date (fallback chain: email body -> subject)
  date_match = (
      re.search(r"Ihre Fahrt(?:en)? vom\s*(\d{2}\.\d{2}\.\d{4})", full_text)
      or re.search(r"Ihre Fahrt(?:en)? vom\s*(\d{2}\.\d{2}\.\d{4})", subject)
  )
  trip_date = date_match.group(1) if date_match else "Unknown"

  return [{
      "date": trip_date,
      "daily_total_chf": daily_total,
  }]


def save_to_csv(trips: list[dict], filename: str):
  """Writes extracted trips to a CSV file."""
  columns = [
      "date",
      "daily_total_chf",
  ]
  with open(filename, mode="w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=columns)
    writer.writeheader()
    writer.writerows(trips)

  print(f"[+] Saved {len(trips)} trip legs to {os.path.abspath(filename)}")


def upload_to_gcs(local_path: str, bucket_name: str):
  from google.cloud import storage

  client = storage.Client()
  blob = client.bucket(bucket_name).blob("easyride_trips.csv")
  blob.upload_from_filename(local_path)
  print(f"[+] Uploaded to gs://{bucket_name}/easyride_trips.csv")


if __name__ == "__main__":
  user = os.environ["GMAIL_USER"]
  pw = os.environ["GMAIL_APP_PASSWORD"]
  bucket = os.getenv("GCS_BUCKET")
  out_file = "/tmp/easyride_trips.csv"

  fetch_easyride_trips(user, pw, label="SBB", output_file=out_file)

  if bucket and os.path.exists(out_file):
    upload_to_gcs(out_file, bucket)