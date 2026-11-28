#!/usr/bin/env python3
import os
import re

def fix_imports_in_file(filepath):
    with open(filepath, 'r', encoding='utf-8') as f:
        content = f.read()
    
    original = content
    
    # Fix default imports - map old flat paths to new safigrids subfolder structure
    replacements = [
        ("import Card from './Card';", "import Card from './Card/Card.jsx';"),
        ("import Button from './Button';", "import Button from './Form/Button.jsx';"),
        ("import Input from './Input';", "import Input from './Form/Input.jsx';"),
        ("import Modal from './Modal';", "import Modal from './Modal/Modal.jsx';"),
        ("import Toast from './Toast';", "import Toast from './Notification/Toast.jsx';"),
    ]
    
    for old, new in replacements:
        content = content.replace(old, new)
    
    # Fix ThemeContext import
    content = re.sub(
        r"import \{[^}]+\} from './ThemeContext';",
        "import { ThemeProvider } from './components/ThemeContext.jsx';",
        content
    )
    
    if content != original:
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(content)
        return True
    return False

def main():
    src_dir = "web_ui/src"
    fixed_count = 0
    
    for root, dirs, files in os.walk(src_dir):
        for filename in files:
            if filename.endswith('.jsx') or filename.endswith('.js'):
                filepath = os.path.join(root, filename)
                if fix_imports_in_file(filepath):
                    print(f"Fixed: {filepath}")
                    fixed_count += 1
    
    print(f"\nTotal files fixed: {fixed_count}")

if __name__ == "__main__":
    main()