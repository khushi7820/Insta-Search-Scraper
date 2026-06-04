import os
import subprocess
import time
from config import ADB_PATH
from ui_parser import find_copy_link_button


# LDPlayer ek hi instance ko 2 serials pe dikha sakta hai:
#   emulator-5554  AUR  emulator-5554
# Isliye device ko HARDCODE mat karo — runtime pe resolve karo.
# Warna "-s emulator-5554" tab fail hota hai jab wo serial connected na ho,
# aur tab har tap/swipe (home refresh, reel scroll, sab) silently fail ho jata hai.

LDPLAYER_HOST = "emulator-5554"


def _resolve_device():
    """Ek working ADB serial dhundo.
    1. LDPlayer ka network port connect karne ki koshish (best-effort)
    2. 'adb devices' se online device list parse karo
    3. emulator-5554 ko prefer karo, nahi to pehla available device.
    """
    # Step 1: LDPlayer ka port connect karne ki koshish
    try:
        subprocess.run(
            f'"{ADB_PATH}" connect {LDPLAYER_HOST}',
            shell=True, capture_output=True, text=True, timeout=10
        )
    except Exception:
        pass

    # Step 2: online devices parse karo
    devices = []
    try:
        out = subprocess.check_output(
            f'"{ADB_PATH}" devices',
            shell=True, stderr=subprocess.DEVNULL, timeout=10
        ).decode("utf-8", errors="ignore")
        for line in out.splitlines()[1:]:
            parts = line.split()
            if len(parts) == 2 and parts[1] == "device":
                devices.append(parts[0])
    except Exception:
        pass

    # Step 3: best serial choose karo
    if LDPLAYER_HOST in devices:
        return LDPLAYER_HOST
    if devices:
        return devices[0]

    # Kuch na mile to default lauta do (errors clear rakhne ke liye)
    return LDPLAYER_HOST


ADB_DEVICE = _resolve_device()
print(f"[INFO] Using ADB device: {ADB_DEVICE}")


def run_adb(command):
    full_command = f'"{ADB_PATH}" -s {ADB_DEVICE} {command}'
    result = subprocess.run(full_command, shell=True, capture_output=True, text=True)
    if result.returncode != 0:
        print(f"[WARN] ADB command failed with code {result.returncode}: {full_command}\nStdout: {result.stdout}\nStderr: {result.stderr}")
    else:
        print(f"[INFO] ADB command succeeded: {full_command}")
    return result


def check_device():
    run_adb("devices")


def get_screen_size():
    try:
        cmd = f'"{ADB_PATH}" -s {ADB_DEVICE} shell wm size'
        output = subprocess.check_output(
            cmd,
            shell=True,
            stderr=subprocess.DEVNULL
        ).decode('utf-8', errors='ignore')

        for line in output.splitlines():
            if "size" in line.lower():
                parts = line.split(":")[-1].strip().split("x")
                if len(parts) == 2:
                    return int(parts[0]), int(parts[1])
    except Exception:
        pass

    return 1080, 2400


def is_instagram_active():
    """
    Multiple methods se Instagram active check karta hai.
    LDPlayer ke naye Android version pe bhi kaam karta hai.
    """
    # METHOD 1: dumpsys activity (most reliable)
    try:
        cmd = f'"{ADB_PATH}" -s {ADB_DEVICE} shell dumpsys activity activities'
        output = subprocess.check_output(
            cmd, shell=True, stderr=subprocess.DEVNULL, timeout=5
        ).decode('utf-8', errors='ignore')

        for line in output.splitlines():
            line_lower = line.lower()
            if (
                "topresumedactivity" in line_lower
                or "mresumedactivity" in line_lower
                or "resumedactivity" in line_lower
            ):
                if "com.instagram.android" in line_lower:
                    return True
    except Exception:
        pass

    # METHOD 2: dumpsys window
    try:
        cmd = f'"{ADB_PATH}" -s {ADB_DEVICE} shell dumpsys window windows'
        output = subprocess.check_output(
            cmd, shell=True, stderr=subprocess.DEVNULL, timeout=5
        ).decode('utf-8', errors='ignore')

        for line in output.splitlines():
            line_lower = line.lower()
            if (
                "mcurrentfocus" in line_lower
                or "mfocusedapp" in line_lower
                or "mfocusedwindow" in line_lower
            ):
                if "com.instagram.android" in line_lower:
                    return True
    except Exception:
        pass

    return False


def open_instagram():
    run_adb(
        "shell monkey -p com.instagram.android -c android.intent.category.LAUNCHER 1"
    )


def tap(x, y):
    # Prevent accidental taps into comment section — defensive check
    try:
        from ui_parser import is_point_in_comment_area, dump_ui
        # Refresh UI quickly and check
        dump_ui()
        if is_point_in_comment_area(x, y, "ui.xml"):
            print(f"[WARN] Tap at ({x},{y}) overlaps comment area — skipping to avoid opening comments")
            return
    except Exception:
        # If UI check fails, fall back to original behavior
        pass

    run_adb(f"shell input tap {x} {y}")


def swipe(x1, y1, x2, y2, duration=300):
    cmd = (
        f'shell input touchscreen swipe '
        f'{x1} {y1} {x2} {y2} {duration}'
    )
    run_adb(cmd)


def back():
    run_adb("shell input keyevent 4")


def force_stop_instagram():
    run_adb("shell am force-stop com.instagram.android")


def take_screenshot(filename="screen.png"):
    run_adb(f"shell screencap -p /sdcard/{filename}")
    run_adb(f"pull /sdcard/{filename} {filename}")


# TAP SHARE BUTTON
def tap_share():
    run_adb("shell input tap 995 1515")


# TAP COPY LINK BUTTON
def tap_copy_link():
    coords = find_copy_link_button()
    if coords:
        x, y = coords
        run_adb(f"shell input tap {x} {y}")
        print(f"[INFO] Tapped Copy Link at ({x}, {y}) using dynamic lookup")
    else:
        run_adb("shell input tap 645 1865")
        print("[WARN] Dynamic lookup failed – using fallback coordinates (645, 1865)")


# READ ANDROID CLIPBOARD
def get_clipboard():
    import re

    try:
        cmd = f'"{ADB_PATH}" -s {ADB_DEVICE} shell dumpsys clipboard'

        output = subprocess.check_output(
            cmd, shell=True
        ).decode("utf-8", errors="ignore")

        print(f"\nRAW CLIPBOARD:\n{output}\n")

        match = re.search(r'https://[^\s]+', output)
        if match:
            return match.group(0)
    except Exception as e:
        print(f"\nClipboard Error: {e}\n")

    return "NO_LINK_FOUND"


# PASTE CLIPBOARD
def paste_clipboard():
    run_adb("shell input keyevent 279")


# NATIVE ANDROID CLIPBOARD
def get_clipboard_native():
    """Retrieve Instagram reel link from clipboard"""
    try:
        cmd = f'"{ADB_PATH}" -s {ADB_DEVICE} shell service call clipboard 2'

        result = subprocess.check_output(
            cmd, shell=True, stderr=subprocess.DEVNULL
        ).decode('utf-8', errors='ignore')

        import re
        match = re.search(
            r'https?://(?:www\.)?instagram\.com/reel/[^\s\"]+',
            result
        )

        if match:
            return match.group(0)

        # FALLBACK
        fallback = get_clipboard()
        if fallback != "NO_LINK_FOUND":
            return fallback

        return "NO_LINK_FOUND"

    except Exception as e:
        print(f"\nClipboard Error (native): {e}\n")
        try:
            return get_clipboard()
        except Exception:
            return "NO_LINK_FOUND"


def tap_copy_link_ocr():
    import easyocr

    print("\nUsing OCR for Copy Link...\n")

    run_adb("shell screencap -p /sdcard/screen.png")
    run_adb("pull /sdcard/screen.png screen.png")

    reader = easyocr.Reader(['en'])
    results = reader.readtext("screen.png")

    for result in results:
        bbox, text, confidence = result
        detected = text.lower()
        print(f"OCR DETECTED: {detected}")

        if "copy" in detected and "link" in detected:
            x = int((bbox[0][0] + bbox[2][0]) / 2)
            y = int((bbox[0][1] + bbox[2][1]) / 2)
            print(f"\nTapping Copy Link at ({x}, {y})\n")
            tap(x, y)
            return True

    print("\nCopy Link not found via OCR\n")
    return False
    print("\nSCREEN SIZE:")
print(get_screen_size())