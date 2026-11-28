#!/usr/bin/env python3
# Re-layout ELA button and quality selector in media_tab.py

with open('src/view/tabs/media_tab.py', 'r', encoding='utf-8') as f:
    lines = f.readlines()

# Find key line positions (1-indexed)
toolbar_line = None
loop_line = None
stretch_line = None
sens_start_line = None
ela_frame_line = None

for i, line in enumerate(lines):
    l = line.strip()
    if 'analysis_toolbar = QHBoxLayout()' in l and toolbar_line is None:
        toolbar_line = i
    if 'for mode, title in analyses:' in l and loop_line is None:
        loop_line = i
    if 'analysis_toolbar.addStretch()' in l and stretch_line is None:
        stretch_line = i
    if 'analysis_toolbar.addWidget(QLabel("Empfindlichkeit:"))' in l and sens_start_line is None:
        sens_start_line = i
    if 'ela_frame = QWidget()' in l and ela_frame_line is None:
        ela_frame_line = i

print(f'Toolbar: {toolbar_line+1}, Loop: {loop_line+1}, Stretch: {stretch_line+1}, Sens: {sens_start_line+1}, ELAframe: {ela_frame_line+1}')

# New approach:
# 1. Skip the stretch line (stretch_line)
# 2. After the loop blank line, insert ela_frame addition
# 3. Keep sensitivity after the ELA frame
# 
# The structure after changes should be:
# [toolbar decl] [loop for buttons] [blank] [ELA frame addition] [sensitivity] [add to inner layout]
# (no stretch)

# Build new lines
new_lines = []
for i, line in enumerate(lines):
    line_num = i + 1
    
    # Skip the stretch line
    if line_num == stretch_line:
        continue
    
    # Keep all other lines for now
    new_lines.append(line)

# Now find the blank line after the loop and insert ELA frame addition
# The loop goes from toolbar_line to loop_line
# After the loop, there's a blank line, then what was the stretch (now removed), 
# then sensitivity
# 
# We need to insert: analysis_toolbar.addWidget(ela_frame)
# after the blank line that follows the loop

# Find the blank line that follows the loop
# The loop starts at toolbar_line, and the btn additions go from toolbar_line+1
# After the loop's last btn addition, there should be a blank line
# Then the sensitivity was, but we removed the stretch

# Let me find a blank line between the loop and the sensitivity area
inserted = False
for i, line in enumerate(new_lines):
    # Look for a blank line that could be the right place
    if i > toolbar_line and i < loop_line + 5:
        # This is in the loop area
        # Check if it's a blank line suitable for insertion
        if line.strip() == '' and i > toolbar_line + 2:
            # Insert the ELA frame addition here
            insert_marker = '	analysis_toolbar.addWidget(ela_frame)\n'
            new_lines.insert(i, insert_marker)
            inserted = True
            print(f'Inserted ELA frame at position {i+1}')
            break

if not inserted:
    print('Could not find insertion point for ELA frame')
    # Fallback: insert after the loop area
    # Just insert near the sensitivity area
    for i in range(len(new_lines) - 5, len(new_lines)):
        if new_lines[i].strip() == '':
            new_lines.insert(i, '	analysis_toolbar.addWidget(ela_frame)\n')
            print(f'Inserted ELA frame at fallback position {i+1}')
            break

# Now write the file
with open('src/view/tabs/media_tab.py', 'w', encoding='utf-8') as f:
    f.writelines(new_lines)
print("File written!")