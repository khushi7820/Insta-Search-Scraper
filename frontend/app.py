import customtkinter as ctk
import subprocess
import threading
import time
import sys
import os
import json

# ========== EXE-safe path for internal folder ==========
if hasattr(sys, "_MEIPASS"):
    INTERNAL_DIR = os.path.join(sys._MEIPASS, "internal")
else:
    INTERNAL_DIR = os.path.abspath("../instagramautoflow/internal")

sys.path.append(INTERNAL_DIR)
# =====================================================

import adb_controller

open_instagram = adb_controller.open_instagram

ctk.set_appearance_mode("system")
ctk.set_default_color_theme("blue")


bot_process = None
running = False
seconds = 0


def get_settings_path():
    if getattr(sys, "frozen", False):
        base = os.path.dirname(sys.executable)
    else:
        base = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base, "settings.json")


def update_timer():
    global seconds
    while running:
        mins = seconds // 60
        secs = seconds % 60
        timer_label.configure(text=f"Session Time: {mins:02}:{secs:02}")
        seconds += 1
        time.sleep(1)


def apply_settings():
    print("\n=== Saving Settings ===\n")
    try:
        sheet_name = sheet_id_entry.get().strip()
        target_count = target_count_entry.get().strip()
        auto_em = auto_emulator_var.get()

        data = {
            "sheet_name": sheet_name,
            "target_count": target_count,
            "auto_open_emulator": auto_em
        }

        with open(get_settings_path(), "w") as f:
            json.dump(data, f)

        print(f"\nSettings saved - Sheet: {sheet_name}, Target: {target_count}\n")
        status_label.configure(text="Status: Settings Saved", text_color="green")

    except Exception as e:
        print(f"\nERROR: {e}\n")
        import traceback
        traceback.print_exc()


def test_connection():
    print("\n=== Testing Connection ===\n")
    try:
        from config import ADB_PATH
        result = subprocess.run(
            f'"{ADB_PATH}" devices',
            shell=True,
            capture_output=True,
            text=True
        )
        print(f"ADB Output:\n{result.stdout}")
        if "device" in result.stdout:
            print("ADB Connected")
            status_label.configure(text="Status: ADB Connected", text_color="green")
        else:
            print("No device found")
            status_label.configure(text="Status: No Device", text_color="red")
    except Exception as e:
        print(f"Test failed: {e}")


def start_bot():
    global bot_process, running, seconds

    if bot_process is not None:
        return

    apply_settings()

    seconds = 0

    status_label.configure(text="Status: Running", text_color="green")
    start_button.configure(state="disabled")
    stop_button.configure(state="normal")

    if auto_emulator_var.get():
        print("\nChecking LDPlayer...\n")
        try:
            devices = subprocess.check_output("adb devices", shell=True).decode()
            if "emulator" not in devices:
                print("\nStarting LDPlayer...\n")
                subprocess.Popen(r"C:\LDPlayer\LDPlayer9\dnplayer.exe")
                time.sleep(20)
            else:
                print("\nLDPlayer already running\n")
        except Exception as e:
            print(f"\nLDPlayer check: {e}\n")

    print("\nOpening Instagram...\n")
    open_instagram()
    time.sleep(8)

    #print("\nNavigating to Search tab...\n")
    #adb_controller.tap(756, 2330)
    #time.sleep(3)

    #print("\nTapping search again for TOP of grid...\n")
    #adb_controller.tap(756, 2330)
    #time.sleep(3)

    print("\nStarting Search Grid Scraper...\n")

    def run_scraper():
        try:
            import search_scraper
            search_scraper.run_test()
        except Exception as e:
            print(f"\nScraper crashed: {e}\n")
            import traceback
            traceback.print_exc()

    threading.Thread(target=run_scraper, daemon=True).start()
    bot_process = "thread"

    running = True
    threading.Thread(target=update_timer, daemon=True).start()


def stop_bot():
    global bot_process, running

    if bot_process:
        if bot_process != "thread":
            try:
                bot_process.terminate()
            except Exception:
                pass

        bot_process = None
        running = False

        status_label.configure(text="Status: Stopped", text_color="red")
        timer_label.configure(text="Session Time: 00:00")
        start_button.configure(state="normal")
        stop_button.configure(state="disabled")


# UI BUILD
app = ctk.CTk()
app.geometry("820x680")
app.title("Search Grid Scraper")
app.resizable(False, False)

title = ctk.CTkLabel(
    app,
    text="Instagram Search Grid Scraper",
    font=("Arial", 26, "bold")
)
title.pack(pady=(28, 4))

subtitle = ctk.CTkLabel(
    app,
    text="Long Press + Screenshot + Save",
    font=("Arial", 13),
    text_color="gray"
)
subtitle.pack(pady=(0, 16))

status_label = ctk.CTkLabel(app, text="Status: Idle", font=("Arial", 16))
status_label.pack(pady=4)

timer_label = ctk.CTkLabel(app, text="Session Time: 00:00", font=("Arial", 15))
timer_label.pack(pady=4)

ctk.CTkLabel(app, text="-" * 60, text_color="gray").pack(pady=12)

ctk.CTkLabel(app, text="Scraper Settings", font=("Arial", 14, "bold")).pack(pady=(4, 8))

sheet_frame = ctk.CTkFrame(app)
sheet_frame.pack(padx=40, fill="x", pady=3)

sheet_row = ctk.CTkFrame(sheet_frame, fg_color="transparent")
sheet_row.pack(fill="x", padx=16, pady=(12, 6))

ctk.CTkLabel(sheet_row, text="Google Sheet Name", width=160, anchor="w").pack(side="left")

sheet_id_entry = ctk.CTkEntry(sheet_row, width=420)
sheet_id_entry.pack(side="right")

target_row = ctk.CTkFrame(sheet_frame, fg_color="transparent")
target_row.pack(fill="x", padx=16, pady=6)

ctk.CTkLabel(target_row, text="Target Videos", width=160, anchor="w").pack(side="left")

target_count_entry = ctk.CTkEntry(target_row, width=120)
target_count_entry.insert(0, "100")
target_count_entry.pack(side="right")

auto_emulator_var = ctk.BooleanVar(value=True)
auto_emulator_checkbox = ctk.CTkCheckBox(
    sheet_frame,
    text="Auto Open Emulator",
    variable=auto_emulator_var
)
auto_emulator_checkbox.pack(anchor="w", padx=20, pady=(8, 12))

settings_btn_frame = ctk.CTkFrame(sheet_frame, fg_color="transparent")
settings_btn_frame.pack(pady=(5, 10))

test_btn = ctk.CTkButton(
    settings_btn_frame,
    text="Test Connection",
    width=140,
    command=test_connection
)
test_btn.pack(side="left", padx=10)

save_btn = ctk.CTkButton(
    settings_btn_frame,
    text="Save Settings",
    width=140,
    command=apply_settings
)
save_btn.pack(side="left", padx=10)

try:
    with open(get_settings_path(), "r") as f:
        saved = json.load(f)
    sheet_id_entry.insert(0, saved.get("sheet_name", "Viral Reels Data"))
    target_count_entry.delete(0, "end")
    target_count_entry.insert(0, saved.get("target_count", "100"))
    auto_emulator_var.set(saved.get("auto_open_emulator", True))
except Exception:
    sheet_id_entry.insert(0, "Viral Reels Data")

ctk.CTkLabel(app, text="-" * 60, text_color="gray").pack(pady=14)

btn_frame = ctk.CTkFrame(app, fg_color="transparent")
btn_frame.pack(pady=10)

start_button = ctk.CTkButton(
    btn_frame,
    text="START",
    width=200,
    height=52,
    font=("Arial", 16, "bold"),
    fg_color="#1a8cff",
    hover_color="#0066cc",
    command=start_bot
)
start_button.pack(side="left", padx=12)

stop_button = ctk.CTkButton(
    btn_frame,
    text="STOP",
    width=200,
    height=52,
    font=("Arial", 16, "bold"),
    fg_color="#cc2200",
    hover_color="#991a00",
    state="disabled",
    command=stop_bot
)
stop_button.pack(side="left", padx=12)

ctk.CTkLabel(app, text="Activity Logs", font=("Arial", 14, "bold")).pack(pady=(10, 5))

logs_box = ctk.CTkTextbox(app, height=100)
logs_box.pack(fill="x", padx=40, pady=(0, 10))
logs_box.insert("end", "Application Ready...\n")

footer = ctk.CTkLabel(
    app,
    text="Search Grid Scraper v1.0",
    font=("Arial", 12),
    text_color="gray"
)
footer.pack(side="bottom", pady=16)

app.mainloop()