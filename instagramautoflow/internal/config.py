import os

# ADB AUTO-DETECT — Client ke kisi bhi laptop pe kaam karega
_PATHS = [
    r"C:\LDPlayer\LDPlayer9\adb.exe",
    r"D:\LDPlayer\LDPlayer9\adb.exe",
    r"E:\LDPlayer\LDPlayer9\adb.exe",
    r"C:\Program Files\LDPlayer\LDPlayer9\adb.exe",
    r"C:\Program Files (x86)\LDPlayer\LDPlayer9\adb.exe",
    r"C:\ChangZhi\LDPlayer\LDPlayer9\adb.exe",
    r"C:\Users\Khushi\AppData\Local\Android\Sdk\platform-tools\adb.exe",
]


def _find_adb():
    for p in _PATHS:
        if os.path.exists(p):
            return p
    return "adb"


ADB_PATH = _find_adb()
print(f"[Config] ADB Path: {ADB_PATH}")

# Watch timing

MIN_WATCH_TIME = 5
MAX_WATCH_TIME = 10


# Swipe settings
SWIPE_DURATION = 450

SWIPE_START_X = 540
SWIPE_START_Y = 2100

SWIPE_END_X = 540
SWIPE_END_Y = 350

# Randomization

RANDOM_SCROLL = False  # deterministic scrolling

# Google Sheet

SHEET_NAME = "Viral Reels Data"