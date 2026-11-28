#!/usr/bin/env python3
import sys

with open('src/view/tabs/media_tab.py', 'rb') as f:
    raw = f.read()
lines = raw.split(b'\n')

# Delete lines 179-192 (0-indexed) which contain the ELA frame and sensitivity
# Keep lines 178 (blank after loop) and lines from 193 onwards

# Delete indices 179-192 (14 lines)
del lines[179:193]

with open('src/view/tabs/media_tab.py', 'wb') as f:
    f.write(b'\n'.join(lines))
print('Fixed')