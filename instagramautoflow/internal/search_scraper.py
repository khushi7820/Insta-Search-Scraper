import time

from adb_controller import run_adb, take_screenshot, back, is_instagram_active
from google_sheets import save_search_grid_data, _normalize_save_key
from ui_dump import dump_ui
import ui_parser


GRID = [
    (178, 503),
    (540, 503),
    (900, 503),

    (178, 903),
    (540, 903),
    (900, 903),

    (178, 1303),
    (540, 1303),
    (900, 1303),

    (178, 1903),
    (540, 1903),
    (900, 1903),

    (178, 2203),
    (540, 2203),
    (900, 2203),
]

TARGET_UNIQUE_REELS = 50


def open_instagram_home():

    print("Opening Instagram Home...")

    run_adb(
        "shell monkey -p com.instagram.android -c android.intent.category.LAUNCHER 1"
    )

    time.sleep(8)


def go_to_search():

    print("Opening Search Tab...")

    run_adb(
        "shell input tap 756 2328"
    )

    time.sleep(4)


#def refresh_search_page():
 #   """Refresh the Search tab using the same logic as end-of-cycle refresh."""
  #  print("[INFO] Refreshing Search page...")
   # go_to_search()
    # Verification step: ensure we are on Search after refresh
    #if not ensure_on_search():
     #   print("[WARN] Search refresh did not land on Search page; retrying once.")
      #  go_to_search()
       # time.sleep(4)
        #return ensure_on_search()
    #return True
def refresh_search_page():
    """Refresh Search tab using pull-down gesture (like mobile pull-to-refresh)."""
    print("[INFO] Refreshing Search page with pull-down gesture...")
    
    # Step 1: Make sure we're on Search tab
    go_to_search()
    time.sleep(2)
    
    # Step 2: Pull-to-refresh gesture
    # Swipe from middle (Y=800) DOWN to bottom (Y=1800)
    # This pulls content DOWN to trigger refresh
    print("[INFO] Pulling page down to refresh...")
    run_adb("shell input swipe 540 800 540 1800 600")
    time.sleep(4)  # Wait for refresh animation
    
    print("[INFO] Refresh complete")
    
    # Verification
    if not ensure_on_search():
        print("[WARN] Search refresh failed; retrying...")
        go_to_search()
        time.sleep(4)
        return ensure_on_search()
    
    return True

def ensure_on_search(retries=3):
    """Ensure the device is showing the Search grid.

    Uses UI dump + parser heuristics. If not on the Search grid, try
    backing out, then relaunch Home->Search. Non-invasive recovery only.
    """
    for attempt in range(retries):
        try:
            dump_ui()
            # If grid item found, we're on Search
            item = ui_parser.find_first_grid_item("ui.xml")
            if item:
                return True

            # Try backing out once (close unexpected overlays)
            back()
            time.sleep(0.6)
            dump_ui()
            item = ui_parser.find_first_grid_item("ui.xml")
            if item:
                return True

            # Stronger recovery: try tapping the Search tab directly
            go_to_search()
            time.sleep(2)
            dump_ui()
            item = ui_parser.find_first_grid_item("ui.xml")
            if item:
                return True

        except Exception:
            pass

    return False


def long_press(x, y):

    run_adb(
        f"shell input swipe {x} {y} {x} {y} 3000"
    )


def ensure_instagram_running():
    """Check if Instagram is running. If not, reopen it."""
    if not is_instagram_active():
        print("[WARN] Instagram not running. Reopening...")
        open_instagram_home()
        return False  # Indicates app was just reopened
    return True


def get_reel_data_at_coordinate(x, y, xml_path="ui.xml"):
    """
    Extract reel username and views at coordinate (x, y) without saving.
    Returns (username, views) or (None, None) if not found.
    """
    try:
        popup_username, _ = ui_parser.find_creator_username(xml_path)
        if popup_username:
            views = ui_parser.find_views(xml_path) or "UNKNOWN"
            return popup_username, views
        
        username, views = ui_parser.find_grid_item_data(x, y, xml_path)
        if not username:
            username = None
        if not views:
            views = ui_parser.find_views(xml_path) or "UNKNOWN"
        return username, views
    except Exception:
        return None, None


def check_column1_duplicates(seen_keys):
    """
    Check if first 3 Column-1 reels are all duplicates.
    Column-1 is at x=178; rows are GRID[0], GRID[3], GRID[6].
    Returns True if all 3 are duplicates, False otherwise.
    """
    column1_indices = [0, 3, 6]  # First 3 rows, first column
    
    for idx in column1_indices:
        x, y = GRID[idx]
        
        # Dump UI for this coordinate
        try:
            dump_ui("ui.xml")
        except Exception:
            return False
        
        # Extract data
        username, views = get_reel_data_at_coordinate(x, y, "ui.xml")
        if not username:
            return False
        
        # Normalize and check
        key = _normalize_save_key(username, views)
        if key not in seen_keys:
            # Found a new reel in Column-1
            return False
    
    # All 3 Column-1 reels are duplicates
    return True


def run_test():

    # Check if Instagram is running at start; if not, reopen
    if not ensure_instagram_running():
        time.sleep(2)
    
    # Force Home once at startup
    open_instagram_home()

    go_to_search()

    # Refresh Search once after opening Search initially using the same logic as the 15-reels refresh
    print("[INFO] Refreshing Search page once before starting processing...")
    refresh_search_page()

    processed = 0
    unique_saved = 0
    cycle = 0
    seen_keys = set()

    while unique_saved < TARGET_UNIQUE_REELS:

        cycle += 1
        print(f"\n=== CYCLE {cycle} ===")
        
        # Check if Instagram is still running
        if not ensure_instagram_running():
            print("[INFO] Instagram was reopened. Going to Home -> Search.")
            open_instagram_home()
            go_to_search()
        
        # Check Column-1 duplicates before processing
        print("[INFO] Checking Column-1 reels for new content...")
        col1_all_dup = check_column1_duplicates(seen_keys)
        
        while col1_all_dup:
            print("[WARN] All Column-1 reels are duplicates. Refreshing Search feed...")
            go_to_search()
            time.sleep(4)
            
            # Check again
            col1_all_dup = check_column1_duplicates(seen_keys)
            if not col1_all_dup:
                print("[INFO] New content found in Column-1. Continuing...")
                break

        for x, y in GRID:

            if unique_saved >= TARGET_UNIQUE_REELS:
                break

            print(
                f"\n===== REEL {processed + 1} ====="
            )

            print(
                f"Coordinate: ({x}, {y})"
            )

            # Ensure we're on the Search grid before interacting
            if not ensure_on_search():
                print("[WARN] Could not recover to Search page; attempting direct Search tab tap and skipping this coordinate.")
                # Do not relaunch Instagram or go to Home — only try to get back to Search
                try:
                    back()
                    time.sleep(0.6)
                    go_to_search()
                    time.sleep(2)
                except Exception:
                    pass
                continue

            long_press(x, y)

            time.sleep(8)


            screenshot_name = (
                f"reel_{processed + 1}.png"
            )

            # Capture UI dump immediately after long-press to record popup state
            try:
                ui_parser.dump_ui("ui.xml")
            except Exception:
                pass

            take_screenshot(
                screenshot_name
            )

            dump_ui()

            # Prefer popup username (exact author visible in popup).
            popup_username, _ = ui_parser.find_creator_username("ui.xml")
            source = None
            if popup_username:
                username = popup_username
                views = ui_parser.find_views("ui.xml") or "UNKNOWN"
                source = "popup_ui"
            else:
                username, views = ui_parser.find_grid_item_data(
                    x,
                    y,
                    "ui.xml"
                )
                if not username:
                    username = "UNKNOWN"
                if not views:
                    views = ui_parser.find_views("ui.xml") or "UNKNOWN"
                source = "grid_fallback"

            key = _normalize_save_key(username, views)
            if key in seen_keys:
                print(f"Duplicate skipped: {key}")
            else:
                seen_keys.add(key)
                save_search_grid_data(
                    username,
                    views,
                    screenshot_name
                )
                unique_saved += 1
                print(
                    f"Saved {screenshot_name} ({unique_saved}/{TARGET_UNIQUE_REELS} unique) [source={source}]"
                )

            processed += 1

        if unique_saved < TARGET_UNIQUE_REELS:

            refresh_search_page()

    print(
        "\nFinished."
    )


if __name__ == "__main__":
    run_test()