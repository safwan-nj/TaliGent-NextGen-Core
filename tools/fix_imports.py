#!/usr/bin/env python3
import os
import re

COMPONENTS_DIR = "web_ui/src/components"

# Map of old import names to new paths in safigrids structure
IMPORT_MAP = {
    "from './Card'": "from './Card/Card.jsx'",
    "from './Button'": "from './Form/Button.jsx'",
    "from './Input'": "from './Form/Input.jsx'",
    "from './Modal'": "from './Modal/Modal.jsx'",
    "from './Toast'": "from './Notification/Toast.jsx'",
}

# Also handle named imports like { ThemeProvider } from './ThemeContext'
NAMED_IMPORT_MAP = {
    "from './ThemeContext'": "from './Layout/ThemeContext.jsx'",
}

def fix_file(filepath):
    with open(filepath, 'r', encoding='utf-8') as f:
        content = f.read()
    
    original = content
    
    # Fix default imports
    for old, new in IMPORT_MAP.items():
        content = re.sub(rf"import \w+ {old}", rf"import \w+ {new}", content)
    
    # Fix named imports
    for old, new in NAMED_IMPORT_MAP.items():
        content = re.sub(rf"import \{{[^}}]+\}} {old}", rf"import {{\1}} {new}", content)
    
    if content != original:
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(content)
        return True
    return False

def main():
    fixed_count = 0
    for root, dirs, files in os.walk(COMPONENTS_DIR):
        for filename in files:
            if filename.endswith('.jsx') or filename.endswith('.js'):
                filepath = os.path.join(root, filename)
                if fix_file(filepath):
                    print(f"Fixed: {filepath}")
                    fixed_count += 1
    
    # Also fix App.jsx and other files in src/
    for root, dirs, files in os.walk("web_ui/src"):
        for filename in files:
            if filename.endswith('.jsx') or filename.endswith('.js'):
                filepath = os.path.join(root, filename)
                if not filepath.startswith(COMPONENTS_DIR):
                    if fix_file(filepath):
                        print(f"Fixed: {filepath}")
                        fixed_count += 1
    
    print(f"\nTotal files fixed: {fixed_count}")

if __name__ == "__main__":
    main()