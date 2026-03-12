# Optical Store Invoice & Inventory Entry Tool

This project provides a web application that simplifies how an optical
store records inventory into a Google Spreadsheet.  Instead of
manually typing every item from paper invoices into the sheet, staff
can now **photograph an invoice** with their phone, review the
extracted items and submit them directly to the correct worksheet (tab)
in the spreadsheet.  A fallback manual entry form is also provided for
cases where a photo is unavailable or the extraction needs to be
corrected.

## Why use this tool?

The traditional workflow for many optical stores involves reading
through supplier invoices and copying each item’s details into a
spreadsheet.  This process is repetitive, error‑prone and wastes
valuable time.  The app in this repository aims to:

- **Reduce manual data entry** by automatically extracting line items
  from invoice photos using OCR.
- **Speed up daily operations** by allowing staff to submit multiple
  items at once instead of one row at a time.
- **Maintain existing processes** by writing the results to your
  current Google Sheet.  Each worksheet/tab in your sheet
  corresponds to a brand (e.g. RayBan, Oakley, Emporio Armani,
  Burberry, Prada, Tiffany, MiuMiu, MK, Tory Burch, Coach, Vogue).
- **Provide a clean fallback** for manual entry in case a photo
  cannot be taken or the OCR output needs correction.

## Features

- **Invoice photo upload** – Use your phone’s camera to capture an
  invoice or upload an image file from your computer.  The app
  extracts item details using basic OCR and heuristics (see
  `invoice_parser.py` for the implementation).
- **Review & edit interface** – After extraction, all detected rows
  are presented in a mobile‑friendly table.  You can correct or fill
  in any missing fields before submitting them to the spreadsheet.
- **Multiple line items** – A single invoice may list many frames.
  The app prepares multiple rows and appends each one to the
  corresponding brand worksheet.
- **Manual entry form** – If you prefer to type the data or the
  invoice is unreadable, a simple form lets you submit one record at
  a time.
- **Brand selection** – Choose from a configurable list of supported
  brands.  The selected brand determines which worksheet receives
  the row.
- **User‑friendly input types** – Date pickers for dates, numeric
  inputs for costs, dropdowns for Yes/No fields and brand selection.
- **Flash messages** – Helpful success and error messages show at the
  top of the page after each action.
- **Environment‑based configuration** – Spreadsheet ID, service
  account credentials, brand list, upload directory and secret key
  are set via environment variables (see `.env.example`).
- **Lightweight dependencies** – Uses Flask, gspread, pytesseract and
  Pillow.  No database or user accounts are required.

## Prerequisites

Before running the app you need:

1. **Python 3.8+** installed on your machine.
2. A **Google Spreadsheet** with separate worksheets for each brand you
   plan to track.  Each worksheet must have this header row in order:

   | Date In | Model No. | Color Code | Size | Bridge | Temple | Sunglass | Cost | Cost (Taxed) | Sold | Invoice No. | Invoice Date | Note |

3. A **Google Cloud project** with the Google Sheets API enabled.
4. A **service account** in that project with a downloaded JSON key.
5. The spreadsheet must be **shared with the service account email**
   as an **Editor**.

## Quickstart

1. Clone this repository and change into the project directory:

   ```bash
   git clone https://github.com/your-username/simple-data-entry-google-sheets.git
   cd simple-data-entry-google-sheets
   ```

2. Create a virtual environment and activate it:

   ```bash
   # On Unix/macOS
   python3 -m venv venv
   source venv/bin/activate

   # On Windows
   python -m venv venv
   .\venv\Scripts\Activate.ps1
   ```

3. Install the dependencies:

   ```bash
   pip install -r requirements.txt
   ```

4. Place your downloaded service account JSON file in the project
   directory and name it `service_account.json`.  **Never commit
   this file to version control** – it contains sensitive secrets.

5. Copy `.env.example` to `.env` and fill in at least these values:

   ```dotenv
   SPREADSHEET_ID=your_google_spreadsheet_id_here
   GOOGLE_APPLICATION_CREDENTIALS=service_account.json
   # Optional: override the list of brands (comma‑separated)
   # BRANDS=RayBan,Oakley,Emporio Armani
   # SECRET_KEY=some-random-string-for-flash-messages
   # UPLOAD_FOLDER=uploads
   ```

   If you do not specify `BRANDS`, the app uses a default list of
   common eyewear brands.

6. (Optional) Install **Tesseract OCR** if you want to improve the
   invoice extraction.  On Linux you can typically run
   `sudo apt install tesseract-ocr`.  On macOS, install with
   `brew install tesseract`.  On Windows, download the installer
   from [tesseract-ocr.github.io](https://tesseract-ocr.github.io/).
   Without Tesseract, the invoice parser will return empty rows and
   you can still use the manual entry form.

7. Run the development server:

   ```bash
   python app.py
   ```

8. Open `http://127.0.0.1:5000/upload` on your phone or desktop
   browser.  Upload an invoice image.  Review the extracted items and
   click **Submit to Google Sheets**.  Check your spreadsheet to
   verify that new rows have been added to the correct brand
   worksheets.

9. Alternatively, open `http://127.0.0.1:5000/` to use the manual
   entry form for a single record.

## Configuration

The application reads several configuration values from environment
variables:

- **SPREADSHEET_ID** – The ID of the Google Spreadsheet you want to
  write to.  This is the long string between `/d/` and `/edit` in the
  sheet’s URL.
- **GOOGLE_APPLICATION_CREDENTIALS** – Path to the service account
  JSON key file.  Defaults to `service_account.json` in the project
  root.
- **BRANDS** – Comma‑separated list of brand names used to populate
  dropdowns and determine worksheet names.  The order matters for the
  dropdown.  If omitted, a built‑in list is used.
- **SECRET_KEY** – Flask secret key used to sign session cookies for
  flash messages.  Set this to a random string in production.
- **UPLOAD_FOLDER** – Directory where uploaded invoice images are
  saved.  Defaults to a local `uploads` folder.  The directory will
  be created if it does not exist.

### How the brand mapping works

Whether you submit a record manually or via invoice upload, each
row includes a **Brand** field.  The app looks up a worksheet with
that exact name in your spreadsheet.  If the worksheet exists, the
row is appended with values in the same order as your header row.
If the worksheet does not exist, the submission is rejected and an
error message is shown.  The app **does not create new worksheets**
automatically.  Please create a worksheet for each brand in advance.

## Deployment Notes

You can deploy this app to any platform that supports Python and
Flask.  Popular options include **Render**, **Railway**, and
**PythonAnywhere**.  When deploying:

1. Install the dependencies as above.
2. Upload your code (excluding `service_account.json`) to the
   platform.
3. Configure the environment variables (`SPREADSHEET_ID`,
   `GOOGLE_APPLICATION_CREDENTIALS`, `BRANDS`, `SECRET_KEY`,
   `UPLOAD_FOLDER`) via the hosting provider’s settings interface.
4. Upload or mount the `service_account.json` file privately on the
   server and set `GOOGLE_APPLICATION_CREDENTIALS` to its location.
5. If you plan to use invoice extraction, install Tesseract on the
   server.  Many platforms support custom build steps or provide
   system packages for this.
6. Start the Flask app.  For example, many platforms let you specify
   a start command like `gunicorn app:app`.

After deployment, share the hosted URL with your staff.  They can
access the site from any computer or mobile device.  All
submissions—whether from invoice photos or manual entry—will appear in
the correct worksheets of your Google Spreadsheet.

## Contributing

Contributions are welcome!  If you enhance the invoice parser or the
user interface, please update the documentation accordingly.  Open an
issue for questions or suggestions.