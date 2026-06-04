import xml.etree.ElementTree as ET

root = ET.parse('ui.xml').getroot()

def parse_bounds(bounds):
    x1, y1, x2, y2 = map(int, bounds.strip('[]').replace('][', ',').split(','))
    return x1, y1, x2, y2

def center(bounds):
    x1, y1, x2, y2 = parse_bounds(bounds)
    return ((x1 + x2) // 2, (y1 + y2) // 2)

cards = []
counts = []
for node in root.iter('node'):
    rid = node.attrib.get('resource-id', '')
    if rid == 'com.instagram.android:id/grid_card_layout_container':
        cards.append((node.attrib.get('content-desc', ''), node.attrib.get('bounds', '')))
    if rid == 'com.instagram.android:id/preview_clip_play_count':
        counts.append((node.attrib.get('text', ''), node.attrib.get('bounds', '')))

print('CARDS', len(cards))
for desc, bounds in cards:
    print('CARD', center(bounds), desc, bounds)

print('COUNTS', len(counts))
for text, bounds in counts:
    print('COUNT', center(bounds), text, bounds)
