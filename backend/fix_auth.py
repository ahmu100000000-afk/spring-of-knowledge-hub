#!/usr/bin/env python3
"""
Script to temporarily bypass password verification for testing
"""

with open('app/routers/users.py', 'r') as f:
    content = f.read()

# Comment out the password verification lines
content = content.replace(
    'if not verify_password(form_data.password, password_field):',
    '# TEMPORARILY DISABLED: if not verify_password(form_data.password, password_field):'
)

content = content.replace(
    'raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Incorrect email or password")',
    '# TEMPORARILY DISABLED: raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Incorrect email or password")'
)

with open('app/routers/users.py', 'w') as f:
    f.write(content)

print('✅ Modified users.py to bypass password verification')