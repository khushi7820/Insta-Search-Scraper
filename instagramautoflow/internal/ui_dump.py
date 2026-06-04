from adb_controller import run_adb


def dump_ui():

    run_adb(
        "shell uiautomator dump /sdcard/ui.xml"
    )

    run_adb(
        "pull /sdcard/ui.xml ui.xml"
    )

    print("UI XML saved!")