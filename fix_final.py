with open('src/view/tabs/media_tab.py', 'rb') as f:
    raw = f.read()
lines = raw.split(b'\n')

# Remove lines 181-195 (0-indexed) which contain problematic code
# Keep lines 1-180 and 196+

del lines[181:196]

with open('src/view/tabs/media_tab.py', 'wb') as f:
    f.write(b'\n'.join(lines))
print('Fixed')