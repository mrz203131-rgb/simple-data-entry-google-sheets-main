"""
Flask application for an optical store inventory entry system.

This app exposes a simple web form that lets store staff choose a
glasses brand, enter frame details and submit the record directly into
an existing Google Sheet.  The spreadsheet contains separate
worksheets (tabs) for each brand.  When a submission is made, the app
appends a new row to the worksheet matching the selected brand.  Each
worksheet must already exist in the spreadsheet; if a worksheet is
missing, the app will return a clear error message to the user.

To run the application you need:

- A Google Spreadsheet with worksheets named for each supported brand
  (e.g. ``RayBan``, ``Oakley``, ``Emporio Armani``, etc.), each
  containing a header row with the following columns in order:

    ``Date In``, ``Model No.``, ``Color Code``, ``Size``, ``Bridge``,
    ``Temple``, ``Sunglass``, ``Cost``, ``Cost (Taxed)``, ``Sold``,
    ``Invoice No.``, ``Invoice Date``, ``Note``.

- A Google Cloud service account JSON file with access to the
  spreadsheet.  The spreadsheet must be shared with the service
  account email with at least ``Editor`` permissions.

- Environment variables set for ``SPREADSHEET_ID`` (the ID of the
  spreadsheet) and ``GOOGLE_APPLICATION_CREDENTIALS`` (path to the
  service account JSON file).  You can optionally override the
  ``BRANDS`` variable to specify the list of brand names shown in the
  form.  If ``BRANDS`` is not set, a sensible default list is used.

Dependencies are listed in ``requirements.txt``.  Install them and
start the development server with ``python app.py``.  In development
mode the app runs with ``debug=True`` to show helpful errors.  Do not
enable debug in production.
"""

from __future__ import annotations

import os
from typing import List, Optional

from flask import Flask, render_template, request, redirect, url_for, flash, session
from werkzeug.utils import secure_filename
import gspread
from google.oauth2.service_account import Credentials

app = Flask(__name__)

# Configure secret key and upload folder.  The secret key is used
# for flashing messages and session management.  In production
# environments you should set SECRET_KEY via an environment variable.
app.secret_key = os.getenv("SECRET_KEY", "change-me-in-production")
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER

# Load configuration from environment.  You can override these values
# via environment variables or a .env file if using python-dotenv.
SPREADSHEET_ID: str = os.getenv("SPREADSHEET_ID", "YOUR_SPREADSHEET_ID_HERE")
SERVICE_ACCOUNT_FILE: str = os.getenv(
    "GOOGLE_APPLICATION_CREDENTIALS", "service_account.json"
)
# Comma-separated list of brand names.  Adjust to match your actual
# worksheet names.  Spaces inside brand names are preserved.
BRANDS: List[str] = [brand.strip() for brand in os.getenv(
    "BRANDS",
    "RayBan,Oakley,Emporio Armani,Burberry,Prada,Tiffany,MiuMiu,MK,Tory Burch,Coach,Vogue",
).split(",") if brand.strip()]

# Location to store uploaded invoice images.  Defaults to a local
# ``uploads`` directory in the project root.  You can override this
# via the ``UPLOAD_FOLDER`` environment variable.  The folder will
# be created if it doesn't exist.
UPLOAD_FOLDER: str = os.getenv("UPLOAD_FOLDER", os.path.join(os.path.dirname(__file__), "uploads"))

# Allowed image extensions for invoice uploads.  Only common image
# formats are supported.  Modify this list if you need additional
# formats.
ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "heic", "heif"}

# Required Google Sheets scopes.  We need write access to append rows.
SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]


def get_client() -> gspread.client.Client:
    """Return an authenticated gspread client using the service account.

    Raises FileNotFoundError if the credentials file does not exist.
    """
    if not os.path.exists(SERVICE_ACCOUNT_FILE):
        raise FileNotFoundError(
            f"Service account file not found: {SERVICE_ACCOUNT_FILE}. "
            "Set GOOGLE_APPLICATION_CREDENTIALS to point to your JSON credentials file."
        )
    credentials = Credentials.from_service_account_file(
        SERVICE_ACCOUNT_FILE, scopes=SCOPES
    )
    return gspread.authorize(credentials)


def allowed_file(filename: str) -> bool:
    """Return True if the given filename has an allowed extension.

    Filenames without an extension or with a disallowed extension
    return False.  Extensions are matched case-insensitively.
    """
    if not filename or "." not in filename:
        return False
    ext = filename.rsplit(".", 1)[1].lower()
    return ext in ALLOWED_EXTENSIONS


def get_worksheet_for_brand(client: gspread.client.Client, brand: str) -> Optional[gspread.worksheet.Worksheet]:
    """Return the worksheet for a given brand or None if it doesn't exist.

    Worksheets are matched case-sensitively to the names provided in
    ``BRANDS``.  If the worksheet cannot be found, return ``None``.
    """
    spreadsheet = client.open_by_key(SPREADSHEET_ID)
    try:
        return spreadsheet.worksheet(brand)
    except gspread.exceptions.WorksheetNotFound:
        return None


def parse_invoice_image(image_path: str) -> List[dict]:
    """Extract invoice data from an image.

    This helper delegates to a pluggable parser defined in
    ``invoice_parser.py``.  It returns a list of dictionaries, one
    per line item on the invoice.  Each dict should contain keys
    corresponding to the expected sheet columns (see the list in
    ``submit_extracted``) plus ``brand``.  Missing keys are allowed
    and will result in blank cells in the review form.

    If parsing fails or returns no rows, an empty list is returned.
    """
    try:
        import invoice_parser  # type: ignore
    except ImportError:
        # Fallback parser that returns no data if the module is missing.
        return []
    try:
        rows = invoice_parser.parse_invoice(image_path)  # type: ignore[attr-defined]
        if not isinstance(rows, list):
            return []
        # Ensure each element is a dict
        sanitized_rows: List[dict] = []
        for row in rows:
            if isinstance(row, dict):
                sanitized_rows.append(row)
        return sanitized_rows
    except Exception:
        return []


@app.route("/", methods=["GET"])
def index() -> str:
    """Display the inventory entry form.

    The template uses the ``BRANDS`` list to populate the brand
    dropdown.  Success and error messages are displayed via Flask's
    flashing mechanism.
    """
    return render_template("index.html", brands=BRANDS)


@app.route("/upload", methods=["GET", "POST"])
def upload() -> str:
    """Handle invoice image uploads and show a mobile-friendly form.

    On GET, renders the upload page.  On POST, saves the uploaded
    image to ``UPLOAD_FOLDER``, extracts invoice data using
    ``parse_invoice_image``, and then renders the review page with
    editable rows.  If extraction yields no rows, the review page
    still shows a blank row so the user can enter data manually.
    """
    # Ensure upload folder exists
    os.makedirs(UPLOAD_FOLDER, exist_ok=True)
    if request.method == "POST":
        file = request.files.get("invoice")
        if not file or file.filename == "":
            flash("No file selected.", "error")
            return redirect(request.url)
        if not allowed_file(file.filename):
            flash("Unsupported file type. Please upload a JPG or PNG image.", "error")
            return redirect(request.url)
        filename = secure_filename(file.filename)
        filepath = os.path.join(UPLOAD_FOLDER, filename)
        file.save(filepath)
        # Parse the invoice into a list of dictionaries
        extracted_rows = parse_invoice_image(filepath)
        if not extracted_rows:
            # Provide one blank row for manual entry if nothing was extracted
            extracted_rows = [{}]
        # Store the uploaded filename in the session in case we need to display it later
        session["uploaded_file"] = filename
        return render_template("review.html", rows=extracted_rows, brands=BRANDS)
    return render_template("upload.html")


@app.route("/submit_extracted", methods=["POST"])
def submit_extracted() -> str:
    """Handle submission of extracted invoice rows to Google Sheets.

    Expects form data containing one or more rows.  Each row's fields
    are named using the pattern ``<field>_<index>``, where ``<index>``
    is a zero-based row index.  A hidden ``row_count`` input
    specifies how many rows are present.  The function iterates
    through each row, constructs a list in the correct column order,
    and appends it to the appropriate worksheet based on the selected
    brand.  If any errors occur, an error message is flashed and
    processing stops.
    """
    try:
        row_count = int(request.form.get("row_count", 0))
    except ValueError:
        row_count = 0
    if row_count <= 0:
        flash("No rows to submit.", "error")
        return redirect(url_for("upload"))
    # Determine column order and names
    column_fields = [
        "brand",
        "date_in",
        "model_no",
        "color_code",
        "size",
        "bridge",
        "temple",
        "sunglass",
        "cost",
        "cost_taxed",
        "sold",
        "invoice_no",
        "invoice_date",
        "note",
    ]
    client = None
    worksheet_cache: dict[str, gspread.worksheet.Worksheet] = {}
    # Process each row
    for i in range(row_count):
        # Extract fields for this row
        row_data = {}
        for field in column_fields:
            row_data[field] = request.form.get(f"{field}_{i}", "").strip()
        brand = row_data.get("brand", "")
        if not brand:
            flash(f"Row {i + 1}: Brand is required.", "error")
            return redirect(url_for("upload"))
        if brand not in BRANDS:
            flash(f"Row {i + 1}: Unknown brand '{brand}'.", "error")
            return redirect(url_for("upload"))
        # Prepare row values in the exact order expected by the spreadsheet
        row_values = [
            row_data.get("date_in", ""),
            row_data.get("model_no", ""),
            row_data.get("color_code", ""),
            row_data.get("size", ""),
            row_data.get("bridge", ""),
            row_data.get("temple", ""),
            row_data.get("sunglass", ""),
            row_data.get("cost", ""),
            row_data.get("cost_taxed", ""),
            row_data.get("sold", ""),
            row_data.get("invoice_no", ""),
            row_data.get("invoice_date", ""),
            row_data.get("note", ""),
        ]
        # Lazy initialize the client
        if client is None:
            try:
                client = get_client()
            except Exception as exc:
                app.logger.error("Error creating gspread client: %s", exc)
                flash("Failed to connect to Google Sheets. Please check your credentials.", "error")
                return redirect(url_for("upload"))
        # Retrieve worksheet for brand, caching for efficiency
        worksheet = worksheet_cache.get(brand)
        if worksheet is None:
            worksheet = get_worksheet_for_brand(client, brand)
            if worksheet is None:
                flash(
                    f"Worksheet for brand '{brand}' not found in the spreadsheet. "
                    "Please create a worksheet with that name.",
                    "error",
                )
                return redirect(url_for("upload"))
            worksheet_cache[brand] = worksheet
        try:
            worksheet.append_row(row_values, value_input_option="RAW")
        except Exception as exc:
            app.logger.error("Failed to append row for brand %s: %s", brand, exc)
            flash(
                f"Row {i + 1}: An error occurred while submitting data to Google Sheets.",
                "error",
            )
            return redirect(url_for("upload"))
    flash("Invoice data submitted successfully.", "success")
    return redirect(url_for("upload"))


@app.route("/submit", methods=["POST"])
def submit() -> str:
    """Handle form submission and append data to the appropriate worksheet.

    Required fields are validated server-side.  On success the user is
    redirected back to the home page with a success flash message.  If
    any error occurs (missing worksheet, invalid input, API error), a
    descriptive error message is flashed and the user is redirected
    back to the form.
    """
    # Retrieve form data and strip whitespace
    brand = request.form.get("brand", "").strip()
    date_in = request.form.get("date_in", "").strip()
    model_no = request.form.get("model_no", "").strip()
    color_code = request.form.get("color_code", "").strip()
    size = request.form.get("size", "").strip()
    bridge = request.form.get("bridge", "").strip()
    temple = request.form.get("temple", "").strip()
    sunglass = request.form.get("sunglass", "").strip()
    cost = request.form.get("cost", "").strip()
    cost_taxed = request.form.get("cost_taxed", "").strip()
    sold = request.form.get("sold", "").strip()
    invoice_no = request.form.get("invoice_no", "").strip()
    invoice_date = request.form.get("invoice_date", "").strip()
    note = request.form.get("note", "").strip()

    # Basic validation: ensure required fields are present
    if not brand:
        flash("Please select a brand.", "error")
        return redirect(url_for("index"))
    if brand not in BRANDS:
        flash(f"Unknown brand: {brand}.", "error")
        return redirect(url_for("index"))
    if not date_in:
        flash("Please enter the date the item arrived (Date In).", "error")
        return redirect(url_for("index"))
    if not model_no:
        flash("Please enter the model number.", "error")
        return redirect(url_for("index"))

    # Prepare row in the same order as the sheet columns
    row = [
        date_in,
        model_no,
        color_code,
        size,
        bridge,
        temple,
        sunglass,
        cost,
        cost_taxed,
        sold,
        invoice_no,
        invoice_date,
        note,
    ]
    try:
        client = get_client()
        worksheet = get_worksheet_for_brand(client, brand)
        if worksheet is None:
            flash(
                f"Worksheet for brand '{brand}' not found in the spreadsheet. "
                "Please create a worksheet with that name.",
                "error",
            )
            return redirect(url_for("index"))
        worksheet.append_row(row, value_input_option="RAW")
        flash("Record submitted successfully.", "success")
        return redirect(url_for("index"))
    except Exception as exc:
        app.logger.error("Failed to append row: %s", exc)
        flash("An error occurred while submitting your data. Please try again.", "error")
        return redirect(url_for("index"))


if __name__ == "__main__":
    # Run the development server.  Debug mode provides helpful errors.
    app.run(debug=True)