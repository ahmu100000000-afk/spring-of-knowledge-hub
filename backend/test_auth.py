import passlib
print('Passlib version:', passlib.__version__)

try:
    import bcrypt
    print('bcrypt version:', bcrypt.__version__)
except AttributeError:
    print('bcrypt version attribute error - this is the known issue')

try:
    from passlib.context import CryptContext
    pwd_context = CryptContext(schemes=['bcrypt'], deprecated='auto')
    # Test with a simple password
    test_hash = pwd_context.hash('test123')
    print('✅ Password hashing works')
    print('Test hash:', test_hash)

    # Test verification
    result = pwd_context.verify('test123', test_hash)
    print('✅ Password verification works:', result)
except Exception as e:
    print('❌ Error:', str(e))
    print('❌ This confirms the bcrypt/passlib compatibility issue')