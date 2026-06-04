import os
import xml.etree.ElementTree as ET
import time
import sys
import re

# Reconfigure stdout to use UTF-8 on Windows to avoid 'charmap' encoding errors with unicode/emoji text
try:
    sys.stdout.reconfigure(encoding='utf-8')
except AttributeError:
    pass
from config import ADB_PATH

def dump_ui(local_path="window_dump.xml"):
    """
    Dumps the current Android UI hierarchy and pulls it to the local machine.
    Retries up to 3 times if the XML file is empty, missing, or malformed.
    """
    import subprocess

    # -s flag zaroori hai warna 2 devices (emulator-5554 + 127.0.0.1:5555) pe fail hota hai.
    # Deferred import — circular import avoid karne ke liye (adb_controller iss file ko import karta hai).
    try:
        from adb_controller import ADB_DEVICE
        dev = f"-s {ADB_DEVICE} "
    except Exception:
        dev = ""

    for attempt in range(1, 4):
        print(f"Dumping UI hierarchy on device (attempt {attempt}/3)...")
        try:
            # Delete old local file if it exists to avoid parsing stale dump on failure
            if os.path.exists(local_path):
                os.remove(local_path)

            # Run dump command
            dump_cmd = f'"{ADB_PATH}" {dev}shell uiautomator dump /sdcard/window_dump.xml'
            subprocess.run(dump_cmd, shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

            # Delay to ensure dump is fully written (increase sleep time slightly on retries)
            time.sleep(1.0 + (attempt - 1) * 0.5)

            # Pull file
            pull_cmd = f'"{ADB_PATH}" {dev}pull /sdcard/window_dump.xml {local_path}'
            subprocess.run(pull_cmd, shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            
            # Verify file exists, is non-empty, and is valid XML
            if os.path.exists(local_path) and os.path.getsize(local_path) > 0:
                # Try parsing it to ensure it is valid XML
                try:
                    ET.parse(local_path)
                    return local_path
                except ET.ParseError:
                    print("Pulled XML dump is malformed/incomplete. Retrying...")
            else:
                print("Pulled XML dump is empty or missing. Retrying...")
                
        except Exception as e:
            print(f"Error during UI dump attempt {attempt}: {e}")
            
        time.sleep(1.0)
        
    return local_path

def parse_bounds(bounds_str):
    """
    Parses a bounds string like '[144,1424][288,1512]' and returns (x1, y1, x2, y2).
    """
    match = re.match(r"\[(\d+),(\d+)\]\[(\d+),(\d+)\]", bounds_str)
    if match:
        return tuple(map(int, match.groups()))
    return None

def get_center(bounds_str):
    """
    Calculates the center (x, y) coordinates from a bounds string.
    """
    coords = parse_bounds(bounds_str)
    if coords:
        x1, y1, x2, y2 = coords
        return (x1 + x2) // 2, (y1 + y2) // 2
    return None

def find_element_by_properties(xml_path="window_dump.xml", text=None, desc=None, resource_id=None):
    """
    Searches the XML dump for an element matching text, description, or resource_id.
    Returns (x, y) coordinates of the center of the element, or None if not found.
    """
    if not os.path.exists(xml_path):
        print(f"Error: {xml_path} not found during element search.")
        return None
        
    try:
        tree = ET.parse(xml_path)
        root = tree.getroot()
        
        for node in root.iter('node'):
            node_text = node.attrib.get('text', '').strip()
            node_desc = node.attrib.get('content-desc', '').strip()
            node_id = node.attrib.get('resource-id', '').strip()
            
            match = True
            if text and text.lower() not in node_text.lower():
                match = False
            if desc and desc.lower() not in node_desc.lower():
                match = False
            if resource_id and resource_id.lower() not in node_id.lower():
                match = False
                
            # We must match at least one specified criteria, and all specified criteria must match
            has_criteria = (text is not None) or (desc is not None) or (resource_id is not None)
            if match and has_criteria:
                bounds = node.attrib.get('bounds', '')
                if bounds:
                    center = get_center(bounds)
                    if center:
                        return center
                        
    except Exception as e:
        print(f"Error parsing XML in find_element_by_properties: {e}")
        
    return None

def print_clickable_elements(xml_path="window_dump.xml"):
    """
    Reads the pulled XML file and prints out elements that are clickable
    or contain text / content descriptions.
    """
    if not os.path.exists(xml_path):
        print(f"Error: Could not find '{xml_path}'.")
        return
        
    print(f"\n{'='*50}")
    print(f"CLICKABLE & VISIBLE ELEMENTS FOUND IN UI")
    print(f"{'='*50}")
    
    try:
        tree = ET.parse(xml_path)
        root = tree.getroot()
        
        # Iterate over every node in the XML tree
        count = 0
        for node in root.iter('node'):
            clickable = node.attrib.get('clickable') == 'true'
            text = node.attrib.get('text', '').strip()
            content_desc = node.attrib.get('content-desc', '').strip()
            bounds = node.attrib.get('bounds', '')
            resource_id = node.attrib.get('resource-id', '')
            
            # Print if it's explicitly clickable, or has descriptive content
            if clickable or text or content_desc:
                # Use clean representation or direct printing
                print(f"[{count}] Text: {repr(text)} | Desc: {repr(content_desc)} | Bounds: {bounds} | Clickable: {clickable} | ID: {resource_id}")
                count += 1
                
        print(f"{'='*50}")
        print(f"Total elements matched: {count}")
        
    except Exception as e:
        print(f"Error parsing XML: {e}")

def find_creator_username(xml_path="window_dump.xml"):
    """
    Searches the XML dump for the reel creator's username element.
    Returns (username_text, (x, y) center coords) if found, otherwise (None, None).
    """
    if not os.path.exists(xml_path):
        return None, None
        
    try:
        tree = ET.parse(xml_path)
        root = tree.getroot()

        # Common resource-id patterns that contain the creator username across different layouts
        id_patterns = [
            "clips_author_username",
            "row_feed_header_username",
            "author_username",
            "com.instagram.android:id/row_feed_header_username",
            "com.instagram.android:id/author_username",
        ]

        # 1) Try resource-id based matches first (strong signal)
        for node in root.iter('node'):
            node_id = node.attrib.get('resource-id', '').strip().lower()
            for pat in id_patterns:
                if pat in node_id:
                    username = node.attrib.get('text', '').strip()
                    bounds = node.attrib.get('bounds', '')
                    if username and bounds:
                        center = get_center(bounds)
                        if center:
                            print(f"[ui_parser] find_creator_username: found via resource-id '{node_id}' -> {username}")
                            return username, center

    except Exception as e:
        print(f"Error in find_creator_username: {e}")
        
    return None, None


def find_grid_item_data(x, y, xml_path="ui.xml"):
    """
    Finds the reel username and views for the grid item containing coordinate (x, y).
    """
    if not os.path.exists(xml_path):
        return None, None

    try:
        tree = ET.parse(xml_path)
        root = tree.getroot()

        cards = []
        for node in root.iter('node'):
            desc = node.attrib.get('content-desc', '').strip()
            bounds = node.attrib.get('bounds', '').strip()
            if desc.startswith("Reel by ") and " at row " in desc and bounds:
                username = desc.replace("Reel by ", "").split(" at row ")[0].strip()
                cards.append({
                    "username": username,
                    "bounds": parse_bounds(bounds),
                    "views": None,
                })

        counts = []
        for node in root.iter('node'):
            rid = node.attrib.get('resource-id', '').strip()
            text = node.attrib.get('text', '').strip()
            bounds = node.attrib.get('bounds', '').strip()
            if rid == "com.instagram.android:id/preview_clip_play_count" and text and bounds:
                counts.append({
                    "views": text,
                    "bounds": parse_bounds(bounds),
                })

        def in_bounds(px, py, rect):
            x1, y1, x2, y2 = rect
            return x1 <= px <= x2 and y1 <= py <= y2

        def center(rect):
            x1, y1, x2, y2 = rect
            return ((x1 + x2) // 2, (y1 + y2) // 2)

        target_card = None
        for card in cards:
            if in_bounds(x, y, card["bounds"]):
                target_card = card
                break

        if not target_card and cards:
            best = None
            best_dist = None
            for card in cards:
                cx, cy = center(card["bounds"])
                dist = abs(cx - x) + abs(cy - y)
                if best_dist is None or dist < best_dist:
                    best = card
                    best_dist = dist
            target_card = best

        if not target_card:
            return None, None

        card_x1, card_y1, card_x2, card_y2 = target_card["bounds"]
        candidate_views = None
        for count in counts:
            cx1, cy1, cx2, cy2 = count["bounds"]
            if card_x1 <= cx1 and cx2 <= card_x2 and card_y1 <= cy1 and cy2 <= card_y2:
                candidate_views = count["views"]
                break

        if not candidate_views and counts:
            card_center = center(target_card["bounds"])
            best = None
            best_dist = None
            for count in counts:
                cnt_center = center(count["bounds"])
                dist = abs(card_center[0] - cnt_center[0]) + abs(card_center[1] - cnt_center[1])
                if best_dist is None or dist < best_dist:
                    best = count
                    best_dist = dist
            candidate_views = best["views"]

        return target_card["username"], candidate_views
    except Exception as e:
        print(f"Error in find_grid_item_data: {e}")

    return None, None


def find_views(xml_path="window_dump.xml"):
    """
    Searches the XML dump for a views label or text and returns the raw views string.
    """
    if not os.path.exists(xml_path):
        return None

    try:
        tree = ET.parse(xml_path)
        root = tree.getroot()

        pattern = re.compile(r"([0-9][0-9,\.]*\s*[kKmM]?)(?=\s*views?)")

        for node in root.iter('node'):
            text = node.attrib.get('text', '').strip()
            desc = node.attrib.get('content-desc', '').strip()
            node_id = node.attrib.get('resource-id', '').strip().lower()

            combined = f"{text} {desc} {node_id}".lower()
            if "view" in combined:
                candidate = text or desc
                if candidate:
                    match = pattern.search(candidate)
                    if match:
                        return match.group(1).strip()
                    digits = re.search(r"[0-9][0-9,\.]*\s*[kKmM]?", candidate)
                    if digits:
                        return digits.group(0).strip()

        for node in root.iter('node'):
            node_id = node.attrib.get('resource-id', '').strip().lower()
            if "view" in node_id or "views" in node_id:
                text = node.attrib.get('text', '').strip()
                if text:
                    return text
    except Exception as e:
        print(f"Error in find_views: {e}")

    return None


def check_private_profile(xml_path="window_dump.xml"):
    """
    Checks if the currently open profile is private.
    Returns True if private account indicators are found, otherwise False.
    """
    if not os.path.exists(xml_path):
        return False
        
    try:
        tree = ET.parse(xml_path)
        root = tree.getroot()
        
        for node in root.iter('node'):
            text = node.attrib.get('text', '').strip().lower()
            desc = node.attrib.get('content-desc', '').strip().lower()
            if "account is private" in text or "follow to see" in text or "account is private" in desc or "follow to see" in desc:
                return True
    except Exception as e:
        print(f"Error in check_private_profile: {e}")
        
    return False

def is_on_home(xml_path="window_dump.xml"):
    """
    Checks if the current screen is the Home feed by looking for the Home tab indicator.
    Returns True if Home feed detected, otherwise False.
    """
    if not os.path.exists(xml_path):
        return False
    
    try:
        tree = ET.parse(xml_path)
        root = tree.getroot()
        for node in root.iter('node'):
            node_id = node.attrib.get('resource-id', '').strip()
            node_desc = node.attrib.get('content-desc', '').strip()
            # Home tab typically has resource-id 'feed_tab' or description 'Home'
            if "feed_tab" in node_id or "home" in node_desc.lower():
                return True
    except Exception as e:
        pass
    return False

def is_on_reels(xml_path="window_dump.xml"):
    """Checks if the current screen is a Reel by searching for the reel creator's username element."""
    if not os.path.exists(xml_path):
        return False
    try:
        tree = ET.parse(xml_path)
        root = tree.getroot()
        # Use multiple lightweight signals to determine Reels viewer/feed:
        has_author_username = False
        has_reel_desc = False
        has_reel_resource = False
        has_video_class = False

        for node in root.iter('node'):
            node_id = node.attrib.get('resource-id', '').strip().lower()
            node_desc = node.attrib.get('content-desc', '').strip().lower()
            node_text = node.attrib.get('text', '').strip().lower()
            node_class = node.attrib.get('class', '').strip().lower()

            if "clips_author_username" in node_id:
                has_author_username = True

            # Some layouts show 'Reel by ...' in content-desc for thumbnails/viewer
            if "reel by" in node_desc or "reel" in node_desc:
                has_reel_desc = True

            if "clips" in node_id or "reel" in node_id or "clips_tab" in node_id:
                has_reel_resource = True

            # Video-like classes (SurfaceView/VideoView) indicate viewer
            if "surfaceview" in node_class or "videoview" in node_class or "textureview" in node_class:
                has_video_class = True

        # Decide: require at least one strong signal (author username) OR two weaker signals
        if has_author_username:
            return True

        weak_signals = sum([has_reel_desc, has_reel_resource, has_video_class])
        if weak_signals >= 2:
            return True
    except Exception:
        pass
    return False

def find_profile_reels_tab(xml_path="window_dump.xml"):
    """
    Locates the Reels tab button specifically on a creator's profile page,
    avoiding the global bottom bar Reels tab.
    """
    if not os.path.exists(xml_path):
        return None
        
    try:
        tree = ET.parse(xml_path)
        root = tree.getroot()
        for node in root.iter('node'):
            node_desc = node.attrib.get('content-desc', '').strip()
            node_id = node.attrib.get('resource-id', '').strip()
            bounds = node.attrib.get('bounds', '')
            
            # The profile tabs are placed in the middle of the screen (typically y between 600 and 1300)
            # and should not be the global bottom-bar clips_tab.
            if "clips_tab" not in node_id and bounds:
                coords = get_center(bounds)
                if coords and 600 < coords[1] < 1300:
                    # Match description containing Reels or Clips
                    if "reels" in node_desc.lower() or "clips" in node_desc.lower():
                        return coords
    except Exception as e:
        print(f"Error in find_profile_reels_tab: {e}")
    return None

def find_first_grid_item(xml_path="window_dump.xml"):
    """
    Finds the coordinates of the first post/reel in the profile grid.
    Returns (x, y) if found, otherwise None.
    """
    if not os.path.exists(xml_path):
        return None
        
    try:
        tree = ET.parse(xml_path)
        root = tree.getroot()
        
        # Look for elements representing grid images
        for node in root.iter('node'):
            node_id = node.attrib.get('resource-id', '').strip()
            clickable = node.attrib.get('clickable') == 'true'
            bounds = node.attrib.get('bounds', '')
            
            # On profiles, the grid items are typically 'image_button', 'media_set', etc.
            is_grid = "image_button" in node_id or "media_set_row" in node_id or "media_album" in node_id
            if (is_grid or clickable) and bounds:
                coords = get_center(bounds)
                # First grid item is at the top-left of the grid (typically 700 < y < 1350 and x < 300)
                if coords and 700 < coords[1] < 1350 and coords[0] < 300:
                    return coords
    except Exception as e:
        print(f"Error in find_first_grid_item: {e}")
        
    return None

def find_first_reel_grid_item(xml_path="window_dump.xml", reels_tab_y=720):
    """
    Finds the first reel thumbnail dynamically in the creator's profile reels tab.
    Instead of hardcoded IDs, it uses spatial-logical search:
    - Below the Reels tab (y > reels_tab_y)
    - Above the bottom navigation bar (y < 1380)
    - In the first column (x < 360)
    """
    if not os.path.exists(xml_path):
        return None
        
    try:
        tree = ET.parse(xml_path)
        root = tree.getroot()
        
        best_coords = None
        min_dist_from_tab = 9999
        
        for node in root.iter('node'):
            clickable = node.attrib.get('clickable') == 'true'
            bounds = node.attrib.get('bounds', '')
            node_id = node.attrib.get('resource-id', '').strip()
            
            # Clickable elements or elements matching media layouts
            is_media = "image" in node_id or "media" in node_id or "thumbnail" in node_id or "mini_player" in node_id
            
            if bounds and (clickable or is_media):
                coords = get_center(bounds)
                if coords:
                    x, y = coords
                    # Must be below the Reels tab, above the bottom bar, and in the first column
                    if (reels_tab_y + 20) < y < 1380 and x < 360:
                        dist = y - reels_tab_y
                        if dist < min_dist_from_tab:
                            min_dist_from_tab = dist
                            best_coords = (x, y)
                            
        return best_coords
    except Exception as e:
        print(f"Error in find_first_reel_grid_item: {e}")
        
    return None

if __name__ == "__main__":
    # Test the parser directly when running this script
    dumped_file = dump_ui()
    print_clickable_elements(dumped_file)
    
    username, coords = find_creator_username(dumped_file)
    print("\n--- TEST: FIND CREATOR USERNAME ---")
    if username:
        print(f"Success! Found creator username: '{username}' at center coordinates: {coords}")
    else:
        print("Failed to find creator username in XML.")
def find_copy_link_button(
    xml_path="ui.xml"
):

    """
    Finds the Copy Link button dynamically.
    Returns (x, y) or None.
    """

    if not os.path.exists(xml_path):

        return None

    try:

        tree = ET.parse(xml_path)

        root = tree.getroot()

        for node in root.iter('node'):

            text = (
                node.attrib.get(
                    'text',
                    ''
                ).lower()
            )

            desc = (
                node.attrib.get(
                    'content-desc',
                    ''
                ).lower()
            )

            res_id = (
                node.attrib.get(
                    'resource-id',
                    ''
                ).lower()
            )

            combined = (
                text +
                " " +
                desc +
                " " +
                res_id
            )

            if (

                "copy link" in combined

                or "copylink" in combined

                or "link" in combined

            ):

                bounds = node.attrib.get(
                    'bounds'
                )

                if bounds:

                    center = get_center(
                        bounds
                    )

                    if center:

                        print(
                            f"\n[INFO] Copy Link found at {center}\n"
                        )

                        return center

    except Exception as e:

        print(
            f"\nError in find_copy_link_button: {e}\n"
        )

    return None


def is_point_in_comment_area(x, y, xml_path="window_dump.xml"):
    """Return True if the (x,y) point overlaps a detected comment button/area."""
    if not os.path.exists(xml_path):
        return False
    try:
        tree = ET.parse(xml_path)
        root = tree.getroot()

        for node in root.iter('node'):
            res_id = node.attrib.get('resource-id', '').lower()
            desc = node.attrib.get('content-desc', '').lower()
            text = node.attrib.get('text', '').lower()
            bounds = node.attrib.get('bounds', '')

            if not bounds:
                continue

            # Heuristics: comment button ids or content-desc/texts
            if ('comment' in res_id or 'row_feed_button_comment' in res_id
                    or 'reply' in desc or 'add a comment' in text):

                coords = get_center(bounds)
                if coords:
                    x1, y1, x2, y2 = parse_bounds(bounds)
                    if x1 <= x <= x2 and y1 <= y <= y2:
                        return True

        return False
    except Exception:
        return False


def is_comment_section_open(xml_path="window_dump.xml"):
    """Detect if the large comment overlay/list is currently open.

    Uses heuristics: presence of many 'reply' texts or a large recycler_view overlay.
    """
    if not os.path.exists(xml_path):
        return False
    try:
        tree = ET.parse(xml_path)
        root = tree.getroot()

        # Count reply-related nodes and check for large overlays
        reply_count = 0
        large_overlay = False

        for node in root.iter('node'):
            desc = node.attrib.get('content-desc', '').lower()
            text = node.attrib.get('text', '').lower()
            res_id = node.attrib.get('resource-id', '').lower()
            bounds = node.attrib.get('bounds', '')
            cls = node.attrib.get('class', '').lower()

            if 'reply' in desc or 'replies' in text or 'add a comment' in text:
                reply_count += 1

            if bounds:
                coords = parse_bounds(bounds)
                if coords:
                    x1, y1, x2, y2 = coords
                    height = y2 - y1
                    # If there's a large view occupying central-bottom area, assume comment overlay
                    if height > 400 and y1 > 600 and 'recycler' in cls or 'list' in cls:
                        large_overlay = True

        if reply_count >= 2 or large_overlay:
            return True
    except Exception:
        pass

    return False


