import os
import re
import sys
import json
import time
import gspread

from oauth2client.service_account import (
    ServiceAccountCredentials
)

# GOOGLE SHEETS API SCOPE

scope = [

    "https://spreadsheets.google.com/feeds",

    "https://www.googleapis.com/auth/drive"

]


# ========== CHANGED: EXE-safe JSON path ==========
# Inside EXE: sys._MEIPASS/instagramautoflow-765902aa2dae.json
# In dev:    same folder as this file

if hasattr(sys, "_MEIPASS"):
    CREDENTIALS_FILE = os.path.join(
        sys._MEIPASS,
        "instagramautoflow-765902aa2dae.json"
    )
else:
    CREDENTIALS_FILE = os.path.join(
        os.path.dirname(__file__),
        "instagramautoflow-765902aa2dae.json"
    )
# =================================================


# LOAD CREDENTIALS

credentials = ServiceAccountCredentials.from_json_keyfile_name(

    CREDENTIALS_FILE,
    scope

)


# AUTHORIZE CLIENT

client = gspread.authorize(credentials)


# ========== CHANGED: read sheet name from settings.json ==========
def _get_sheet_name():
    """Read sheet name saved by app.py. Falls back to default."""
    if getattr(sys, "frozen", False):
        base = os.path.dirname(sys.executable)
    else:
        # Dev mode: settings.json lives next to app.py (frontend folder)
        base = os.path.abspath(
            os.path.join(os.path.dirname(__file__), "..", "..", "frontend")
        )

    settings_path = os.path.join(base, "settings.json")

    try:
        with open(settings_path, "r") as f:
          return json.load(f).get(
    "sheet_name",
    "Viral Reels Data"
)
    except Exception:
        return "Viral Reels Data"


SHEET_NAME = _get_sheet_name()

print(f"\n📋 Using Google Sheet: {SHEET_NAME}\n")
# ===================================================================


# OPEN SHEET — Auto-create tab if missing

print(f"\n[INFO] Opening spreadsheet: {SHEET_NAME}")

spreadsheet = client.open(SHEET_NAME)

# Open default Sheet1
try:
    sheet = spreadsheet.sheet1
except Exception:
    sheet = spreadsheet.add_worksheet(title="Sheet1", rows=10000, cols=6)

# AUTO-CREATE "Search Grid Data" tab if missing
try:
    search_grid_sheet = spreadsheet.worksheet("Search Grid Data")
    print(f"[INFO] Found 'Search Grid Data' tab")
except Exception:
    print(f"[INFO] Creating new 'Search Grid Data' tab...")
    search_grid_sheet = spreadsheet.add_worksheet(
        title="Search Grid Data",
        rows=10000,
        cols=6
    )
    search_grid_sheet.update(
        "A1:D1",
        [["Username", "Views", "Screenshot Path", "Timestamp"]]
    )
    print(f"[INFO] Tab created with headers")
# ── HEADER SETUP ──  (unchanged below this line)

headers = [

    "Username",

    "Reposts",

    "Shares",

    "600K+ Reel Link"

]

existing_headers = sheet.row_values(1)


if existing_headers != headers:

    sheet.update(
        "A1:D1",
        [headers]
    )


# ── FORMAT HEADER ROW ──

def format_header():

    worksheet = sheet

    worksheet.format(

        "A1:D1",

        {

            "backgroundColor": {

                "red": 0.1,

                "green": 0.1,

                "blue": 0.18

            },

            "textFormat": {

                "foregroundColor": {

                    "red": 0.91,

                    "green": 0.27,

                    "blue": 0.38

                },

                "bold": True,

                "fontSize": 11

            },

            "horizontalAlignment": "CENTER"

        }

    )


try:

    format_header()

except Exception:

    pass


# ── SAVE FUNCTION ──

def save_reel_data(data):

    row = [

        data["username"],

        data["reposts"],

        data["shares"],

        data["link"]

    ]

    retries = 3

    for attempt in range(retries):

        try:

            sheet.append_row(row)

            print(
                "\n✅ DATA SAVED TO GOOGLE SHEET\n"
            )

            # FORMAT NEW ROW

            last_row = len(
                sheet.get_all_values()
            )

            _format_data_row(last_row)

            return

        except Exception as e:

            print(
                f"\nGoogle Sheet Error: {e}"
            )

            print(
                "\nRetrying...\n"
            )

            time.sleep(5)

    print(
        "\n❌ Failed to save data\n"
    )


# ── ROW FORMATTING ──

def _format_data_row(row_num):

    try:

        # ALTERNATING ROW COLORS

        if row_num % 2 == 0:

            bg = {

                "red": 0.086,

                "green": 0.129,

                "blue": 0.243

            }

        else:

            bg = {

                "red": 0.059,

                "green": 0.204,

                "blue": 0.376

            }


        # FULL ROW FORMAT

        sheet.format(

            f"A{row_num}:D{row_num}",

            {

                "backgroundColor": bg,

                "textFormat": {

                    "foregroundColor": {

                        "red": 0.878,

                        "green": 0.878,

                        "blue": 0.878

                    },

                    "fontSize": 10

                }

            }

        )


        # LINK CELL

        link_val = sheet.cell(
            row_num,
            4
        ).value


        # VALID LINK

        if link_val and "instagram.com" in str(link_val):

            sheet.format(

                f"D{row_num}",

                {

                    "backgroundColor": {

                        "red": 0.0,

                        "green": 0.45,

                        "blue": 0.85

                    },

                    "horizontalAlignment": "LEFT",

                    "textFormat": {

                        "foregroundColor": {

                            "red": 1.0,

                            "green": 1.0,

                            "blue": 1.0

                        },

                        "bold": True,

                        "underline": True,

                        "fontSize": 10

                    }

                }

            )


        # FAILED LINK

        elif link_val == "NO_LINK_FOUND":

            sheet.format(

                f"D{row_num}",

                {

                    "backgroundColor": {

                        "red": 0.6,

                        "green": 0.1,

                        "blue": 0.1

                    },

                    "textFormat": {

                        "foregroundColor": {

                            "red": 1.0,

                            "green": 1.0,

                            "blue": 1.0

                        },

                        "bold": True,

                        "fontSize": 10

                    }

                }

            )

    except Exception as e:

        print(
            f"[WARN] Row formatting failed: {e}"
        )


# ═══════════════════════════════════════════════════════
# (Search grid worksheet helpers removed — project keeps only reel data functions)

from datetime import datetime

def _normalize_save_key(username, views):
    uname = str(username or "").strip()
    if uname.startswith("@"):
        uname = uname[1:]
    uname = re.sub(r"\s+", " ", uname).lower()

    views_norm = str(views or "").strip().lower()
    views_norm = views_norm.replace(" ", "")

    if views_norm:
        return f"{uname}_{views_norm}"
    return uname


saved_keys = set()

# Populate saved_keys from existing sheet rows to avoid duplicates across runs
try:
    existing_rows = search_grid_sheet.get_all_values()
    # Skip header row
    for r in existing_rows[1:]:
        if len(r) >= 2:
            key = _normalize_save_key(r[0], r[1])
            if key:
                saved_keys.add(key)
    print(f"[INFO] Loaded {len(saved_keys)} existing keys from sheet to prevent duplicates.")
except Exception:
    # If sheet read fails, continue with empty set
    pass


def save_search_grid_data(
    username,
    views,
    screenshot_path
):

    # Normalize for consistent dedupe
    key = _normalize_save_key(username, views)

    if key in saved_keys:

        print(
            f"⚠ Duplicate Skipped (sheet): {username} - {views}"
        )
        return

    saved_keys.add(key)

    uname_norm = str(username or "").strip()
    if uname_norm.startswith("@"):
        uname_norm = uname_norm[1:]
    views_norm = str(views or "").strip()

    row = [
        uname_norm,
        views_norm,
        screenshot_path,
        datetime.now().strftime(
            "%Y-%m-%d %H:%M:%S"
        )
    ]

    try:

        search_grid_sheet.append_row(
            row
        )

        print(
            f"✅ Saved: {uname_norm}"
        )

    except Exception as e:

        print(
            f"Google Sheet Error: {e}"
        )