import re
import xml.etree.ElementTree as ET


def parse_bounds(bounds):
    nums = list(map(int, re.findall(r"\d+", bounds)))
    return nums[0], nums[1], nums[2], nums[3]


def get_center(bounds):
    x1, y1, x2, y2 = parse_bounds(bounds)
    return (x1 + x2) // 2, (y1 + y2) // 2


def parse_grid_reels(xml_path="ui.xml"):

    tree = ET.parse(xml_path)
    root = tree.getroot()

    print("\n=== FIRST 50 CONTENT-DESC VALUES ===\n")

    count = 0

    for node in root.iter("node"):

        desc = node.attrib.get("content-desc", "")

        if desc:
            print(desc)

            count += 1

            if count >= 50:
                break

    reels = []

    for node in root.iter("node"):

        desc = node.attrib.get("content-desc", "")

        if "Reel by" not in desc:
            continue

        if "row" not in desc:
            continue

        try:

            match = re.search(
                r"Reel by (.*?) at row (\d+), column (\d+)",
                desc
            )

            if not match:
                continue

            username = match.group(1).strip()
            row = int(match.group(2))
            col = int(match.group(3))

            bounds = node.attrib.get("bounds", "")
            x, y = get_center(bounds)

            views = ""

            for child in node.iter():

                rid = child.attrib.get("resource-id", "")

                if rid.endswith("preview_clip_play_count"):
                    views = child.attrib.get("text", "")
                    break

            reels.append(
                {
                    "row": row,
                    "col": col,
                    "username": username,
                    "views": views,
                    "x": x,
                    "y": y,
                    "bounds": bounds,
                }
            )

        except Exception as e:
            print(f"Parser Error: {e}")

    reels.sort(
        key=lambda r: (r["row"], r["col"])
    )

    return reels


if __name__ == "__main__":

    reels = parse_grid_reels()

    print("\n=== GRID REELS ===\n")

    for index, reel in enumerate(reels, start=1):
        print(
            f"#{index} | "
            f"{reel['views']} | "
            f"{reel['username']} | "
            f"({reel['x']},{reel['y']})"
        )