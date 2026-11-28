with open('src/view/tabs/media_tab.py', 'rb') as f:
    raw = f.read()
lines = raw.split(b'\n')

# Delete lines 179, 180, 181 (0-indexed) which are:
# 179: blank line after the for loop
# 180: analysis_toolbar.addWidget(ela_frame) - causes NameError
# 181: blank line

# Keep line 182 (index 182) which is: analysis_toolbar.addWidget(QLabel("Empfindlichkeit:"))
# and subsequent lines

del lines[179:182]

with open('src/view/tabs/media_tab.py', 'wb') as f:
    f.write(b'\n'.join(lines))
print('Fixed')