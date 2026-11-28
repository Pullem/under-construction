with open('src/view/tabs/media_tab.py', 'rb') as f:
    raw = f.read()
lines = raw.split(b'\n')

# Remove lines 181-193 (0-indexed: 180-192) which contain the ELA frame and sensitivity
# Keep lines 179 (blank after loop) and lines from 194 onwards

del lines[181:194]

with open('src/view/tabs/media_tab.py', 'wb') as f:
    f.write(b'\n'.join(lines))
print('Removed ELA frame and sensitivity section')
"