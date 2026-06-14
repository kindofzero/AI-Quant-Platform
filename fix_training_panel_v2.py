#!/usr/bin/env python
"""Fix training_panel.py by replacing self._method( with self.app._method( in build() method"""

import re

with open('ui_panels/training_panel.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Find the build method
start = content.find('    def build(self, parent: ttk.Frame) -> None:')
if start == -1:
    print("Build method not found")
    exit(1)

# Find where this method ends (next method definition)
build_end = content.find('\n    def ', start + 1)
if build_end == -1:
    build_end = len(content)

# Extract the build method
before_method = content[:start]
method = content[start:build_end]
after_method = content[build_end:]

# Replace all self._method( with self.app._method(
# But skip widget assignments like self.training_log_text =
lines = method.split('\n')
for i, line in enumerate(lines):
    # Skip the first line (def build...)
    if i == 0:
        continue
    
    # Replace self._method( with self.app._method(
    # Use regex to be precise
    line = re.sub(r'\bself\.(_\w+\()', r'self.app.\1', line)
    # Also handle command= references
    line = re.sub(r'command=self\.(_\w+)', r'command=self.app.\1', line)
    # Also handle method calls in lambda
    line = re.sub(r'lambda[^:]*:\s*self\.(_\w+)', r'lambda _event: self.app.\1', line)
    # Also handle textvariable/variable references to app vars (but avoid double replacement)
    if 'self.app.app' not in line:
        line = re.sub(r'textvariable=self\.([a-z_]+)', r'textvariable=self.app.\1', line)
        line = re.sub(r'variable=self\.([a-z_]+)', r'variable=self.app.\1', line)
        line = re.sub(r'target_var=self\.([a-z_]+)', r'target_var=self.app.\1', line)
        line = re.sub(r'values=self\.([a-z_]+)', r'values=self.app.\1', line)
    
    lines[i] = line

method = '\n'.join(lines)

# Write back
with open('ui_panels/training_panel.py', 'w', encoding='utf-8') as f:
    f.write(before_method + method + after_method)

print("✓ Fixed training_panel.py")
print(f"✓ Replaced self._method( with self.app._method( in build() method")
