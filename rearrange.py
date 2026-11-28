#!/usr/bin/env python3
# Rearrange ELA button and quality selector in media_tab.py

with open('src/view/tabs/media_tab.py', 'r', encoding='utf-8') as f:
    lines = f.readlines()

# The section to replace is lines 370-416 (1-based), i.e. indices 369-415
# We'll replace indices 369 through 415 (17 lines) with new code

new_code_lines = [
    '	analysis_toolbar.addStretch()\n',
    '	analysis_toolbar.addWidget(QLabel("Empfindlichkeit:"))\n',
    '	sens = QComboBox()\n',
    '	sens.addItem("Standard", "standard")\n',
    '	sens.addItem("Empfindlich", "empfindlich")\n',
    '	sens.addItem("Sehr empfindlich", "sehr_empfindlich")\n',
    '	sens.currentIndexChanged.connect(view._on_sensitivity_changed)\n',
    '	setattr(view, "bild_sensitivity", sens)\n',
    '	analysis_toolbar.addWidget(sens)\n',
    '\n',
    '	# ELA-Button und Qualität-Regler in einem farbigen Rahmen gruppieren\n',
    '	ela_frame = QWidget()\n',
    '	ela_frame.setStyleSheet(\n',
    '		"QWidget {"\n',
    '		"   border: 2px solid #4a90e2;"\n',
    '		"   border-radius: 6px;"\n',
    '		"   background-color: #2a3a5m;"\n',
    '		"}"\n',
    '	)\n',
    '	ela_layout = QHBoxLayout(ela_frame)\n',
    '	ela_layout.setContentsMargins(6, 6, 6, 6)\n',
    '\n',
    '	ela_layout.addWidget(QLabel("ELA"))\n',
    '	ela_layout.addWidget(getattr(view, "bild_ela_quality", QComboBox()))\n',
    '\n',
    '	analysis_toolbar.addWidget(ela_frame)\n',
    '\n',
    '	analyses_inner.addLayout(analysis_toolbar)\n',
]

# Replace lines 369-415 (0-based) with the new code
# old lines are from index 369 to 415 inclusive (17 lines)
print(f'Old section length: {415 - 369 + 1} = {len(lines[369:416])} lines')
print(f'New code has {len(new_code_lines)} lines')

# Check if the section starts with what we expect
if lines[369].strip().startswith('analysis_toolbar.addStretch()'):
    lines[369:416] = new_code_lines
    with open('src/view/tabs/media_tab.py', 'w', encoding='utf-8') as f:
        f.writelines(lines)
    print('Replacement successful! Lines 370-416 replaced.')
else:
    print('Expected old section not found at line 370')
    # Debug: show what's at line 370
    print(f'Line 370: {lines[369][:50]}')