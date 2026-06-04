import xml.etree.ElementTree as ET

root = ET.parse('ui.xml').getroot()
print('root tag:', root.tag)

patterns = [
    'preview_clip_play_count',
    'clips_author_username',
    'clips_author',
    'author',
    'username',
    'reel',
    'clip',
    'view',
    'views',
]

for pat in patterns:
    print('\nPATTERN:', pat)
    count = 0
    for node in root.iter('node'):
        nid = node.attrib.get('resource-id', '')
        txt = node.attrib.get('text', '')
        desc = node.attrib.get('content-desc', '')
        if pat in nid or pat in txt.lower() or pat in desc.lower():
            print(' ', nid, repr(txt), repr(desc), node.attrib.get('bounds', ''))
            count += 1
            if count >= 25:
                break
    print('TOTAL', count)
