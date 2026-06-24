#!/usr/bin/env python
"""Fix training_panel.py by replacing self = self.app with proper aliasing"""

import re

with open('ui_panels/training_panel.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Find the build method
start = content.find('    def build(self, parent: ttk.Frame) -> None:\n        self = self.app')
if start == -1:
    print("Pattern not found")
    exit(1)

# Find where this method ends (next method definition)
build_end = content.find('\n    def ', start + 1)
if build_end == -1:
    build_end = len(content)

# Extract the build method
before_method = content[:start]
method = content[start:build_end]
after_method = content[build_end:]

# Replace the problematic self = self.app line
method = method.replace(
    '    def build(self, parent: ttk.Frame) -> None:\n        self = self.app\n        container = self._build_scrollable_panel(parent)',
    '''    def build(self, parent: ttk.Frame) -> None:
        # Use 'a' as alias to app to avoid shadowing self and preserve module-level imports
        a = self.app
        container = a._build_scrollable_panel(parent)'''
)

# Now in the method body, replace all `self.` with `a.` EXCEPT:
# - `self.app`
# - `self.top_models_tree = ` and similar widget assignments
# - `self._` method calls that are actually for TrainingPanel

lines = method.split('\n')
for i, line in enumerate(lines):
    # Skip lines that don't need replacement
    if 'self.app' in line:
        continue
    if line.strip().startswith('self.') and '=' in line and '(' not in line.split('=')[0]:
        # This is a widget assignment like self.top_models_tree =
        # Keep it as is for now, we'll handle these specially
        continue
    
    # Replace self. with a. for method calls and attribute access
    # But be careful about patterns
    if 'self.' in line and 'self.app' not in line:
        # Replace method calls first
        line = re.sub(r'self\.(_\w+\()', r'a.\1', line)  # self._method_name( -> a._method_name(
        line = re.sub(r'command=self\.(_\w+)', r'command=a.\1', line)  # command=self._method -> command=a._method
        # Replace attribute accesses
        line = re.sub(r'textvariable=self\.', r'textvariable=a.', line)
        line = re.sub(r'variable=self\.', r'variable=a.', line)
        line = re.sub(r'values=self\.', r'values=a.', line)
        line = re.sub(r'target_var=self\.', r'target_var=a.', line)
        line = re.sub(r'=self\.(\w+)', r'=a.\1', line)  # Any assignment like var=self.attr -> var=a.attr
    
    lines[i] = line

method = '\n'.join(lines)

# Write back
with open('ui_panels/training_panel.py', 'w', encoding='utf-8') as f:
    f.write(before_method + method + after_method)

print("✓ Fixed training_panel.py")
print(f"✓ Processed {len(lines)} lines in build() method")
