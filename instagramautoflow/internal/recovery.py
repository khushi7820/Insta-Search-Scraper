import time
import os
import hashlib
from collections import deque

from adb_controller import tap, back, force_stop_instagram, open_instagram
from ui_parser import dump_ui, find_element_by_properties, is_on_reels, is_on_home
#from reels import open_reels

# Keep a short history of recent UI hashes for stuck detection
_LAST_UI_HASHES = deque(maxlen=6)

def handle_common_popups(xml_file=None):
    """
    Scans the UI for typical pop-ups and alerts (e.g. 'Not now', 'Close', 'Cancel')
    and clicks them to clear the screen.
    """
    if not xml_file:
        xml_file = dump_ui()
        
    popups = [
        "not now", 
        "cancel", 
        "close", 
        "remind me later", 
        "dismiss", 
        "skip",
        "later"
    ]
    
    for popup in popups:
        coords = find_element_by_properties(xml_file, text=popup)
        if not coords:
            coords = find_element_by_properties(xml_file, desc=popup)
        if coords:
            print(f"Safe Recovery: Detected popup button '{popup}' at {coords}. Tapping to clear...")
            tap(coords[0], coords[1])
            time.sleep(2)
            return True
            
    return False

def recover_reels_flow():
    """
    Fulfills Phase 4 & 6: Attempts multiple stages of recovery to restore
    the active Reels feed. Restarts Instagram entirely if necessary.
    """
    print("\n[Safe Recovery] Active Reels feed was lost. Attempting recovery...")
    
    # --- STAGE 1: Check for and clear active popups ---
    xml_file = dump_ui()
    if handle_common_popups(xml_file):
        # Re-check screen after clearing popup
        xml_file = dump_ui()
        if is_on_reels(xml_file):
            print("[Safe Recovery] Successfully recovered Reels feed after closing popup.")
            return True

    # --- STAGE 2: Handle back keys based on where we are ---
    print("[Safe Recovery] Stage 2: Attempting to back out to Reels feed...")
    import xml.etree.ElementTree as ET
    
    xml_file = dump_ui()
    is_profile = False
    try:
        tree = ET.parse(xml_file)
        root = tree.getroot()
        for node in root.iter('node'):
            node_id = node.attrib.get('resource-id', '').strip()
            if "profile_header" in node_id or "profile_tab" in node_id:
                is_profile = True
                break
    except Exception:
        pass
            
    if is_profile:
        print("[Safe Recovery] Detected creator profile screen. Pressing Back once...")
        back()
        time.sleep(2.0)
    else:
        print("[Safe Recovery] Sending Back button...")
        back()
        time.sleep(2.0)
        
    xml_file = dump_ui()
    if is_on_reels(xml_file):
        print("[Safe Recovery] Successfully recovered Reels after Back key.")
        return True
        
    print("[Safe Recovery] Still not on Reels. Sending second Back button...")
    back()
    time.sleep(2.0)
    
    xml_file = dump_ui()
    if is_on_reels(xml_file):
        print("[Safe Recovery] Successfully recovered Reels after second Back key.")
        return True
        
    # --- STAGE 3: Try to tap Reels tab logically ---
    print("[Safe Recovery] Stage 3: Trying to reopen Reels tab logically...")
    open_reels()
    time.sleep(3)
    
    xml_file = dump_ui()
    if is_on_reels(xml_file):
        print("[Safe Recovery] Successfully recovered by tapping Reels tab.")
        return True

    # --- STAGE 4: Force restart Instagram (Ultimate Fallback) ---
    print("[Safe Recovery] Stage 4: Restarting Instagram entirely...")
    force_stop_instagram()
    time.sleep(2)
    open_instagram()
    time.sleep(6) # wait for cold start
    
    # Try one more popup handle just in case start popup appears
    xml_file = dump_ui()
    handle_common_popups(xml_file)
    
    # Navigate to Reels
    open_reels()
    time.sleep(3)
    
    xml_file = dump_ui()
    if is_on_reels(xml_file):
        print("[Safe Recovery] Hard restart recovery successful! Back on Reels feed.")
        return True
        
    print("[Safe Recovery Failed] Could not restore Reels feed.")
    return False


def is_on_reels_feed(xml_file="ui.xml"):
    """Check whether current UI corresponds to Reels feed.

    Uses ui_parser.is_on_reels under the hood but defaults to the
    `ui.xml` produced by the lightweight dumper used across the bot.
    """
    try:
        return is_on_reels(xml_file)
    except Exception:
        return False


def detect_stuck(xml_file="ui.xml"):
    """Detect repeated identical UI dumps indicating a stuck state.

    Returns True when the same UI snapshot appears 3+ times consecutively.
    """
    try:
        if not os.path.exists(xml_file):
            return False

        with open(xml_file, "rb") as f:
            data = f.read()

        h = hashlib.sha256(data).hexdigest()
        _LAST_UI_HASHES.append(h)

        # If last three entries are identical -> stuck
        if len(_LAST_UI_HASHES) >= 3:
            last3 = list(_LAST_UI_HASHES)[-3:]
            if last3[0] == last3[1] == last3[2]:
                print("[Recovery] Detected stuck UI (same dump 3x)")
                return True

    except Exception as e:
        print(f"[Recovery] Stuck detection error: {e}")

    return False


def recover_to_reels(max_attempts=3):
    """Attempt lightweight recovery to the Reels feed.

    Steps per attempt:
    - Press Back (once or twice)
    - Tap Reels icon (275,2270) twice
    - Wait and verify
    Returns True if recovered, False otherwise.
    """
    for attempt in range(1, max_attempts + 1):
        print(f"[Recovery] Attempt {attempt}/{max_attempts} to restore Reels feed")

        # Dump current UI to decide action
        xml_file = dump_ui()
        # If already on reels, done
        if is_on_reels_feed(xml_file):
            print("[Recovery] Already on Reels feed")
            return True

        # If currently on Home feed, avoid Back (which may go deeper) — tap Reels directly
        if is_on_home(xml_file):
            print("[Recovery] Detected Home feed — tapping Reels tab")
            tap(275, 2270)
            time.sleep(1.0)
            dump_ui()
            if is_on_reels_feed("ui.xml"):
                print("[Recovery] Recovered to Reels feed from Home")
                return True
            # else continue to next attempt

        # Try clearing known popups first (safe)
        try:
            # If comment overlay open, close via back
            try:
                from ui_parser import is_comment_section_open
                if is_comment_section_open(xml_file):
                    print("[Recovery] Comment overlay detected — closing via Back")
                    back()
                    time.sleep(1.0)
                    dump_ui()
                    if is_on_reels_feed("ui.xml"):
                        return True
            except Exception:
                pass

            if handle_common_popups(xml_file):
                time.sleep(1.0)
                dump_ui()
                if is_on_reels_feed("ui.xml"):
                    print("[Recovery] Recovered after closing popup")
                    return True
        except Exception:
            pass

        # Conservative Back: press once to back out of dialogs/profiles — avoid multiple backs that may land on Home
        print("[Recovery] Pressing Back once (conservative)")
        back(); time.sleep(0.8)

        # Try tapping Reels tab afterwards to ensure we're on the right section
        tap(275, 2270)
        time.sleep(1.5)

        dump_ui()
        if is_on_reels_feed("ui.xml"):
            print("[Recovery] Recovered to Reels feed")
            return True

    print("[Recovery] recover_to_reels failed after attempts")
    return False
