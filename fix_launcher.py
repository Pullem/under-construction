with open('src/view/tabs/media_tab.py', 'rb') as f:
    raw = f.read()
lines = raw.split(b'\n')

# Remove lines 180-182 (indices 179-181) which contain:
# Line 180: analysis_toolbar.addWidget(ela_frame)  - ela_frame not defined
# Line 181: blank
# Line 182: blank

# Keep line 181 (the blank line after the loop) and line 183 (analysis_toolbar.addWidget(QLabel("Empfindlichkeit:")))
# Actually, let me just remove indices 179, 180, 181 (lines 180, 181, 182)

# Delete indices 179, 180, 181
del lines[179:182]

with open('src/view/tabs/media_tab.py', 'wb') as f:
    f.write(b'\n'.join(lines))
print('Removed ela_frame reference')
"