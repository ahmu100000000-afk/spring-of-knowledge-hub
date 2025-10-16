  from app.utils.auth import get_password_hash
  hashed_password = get_password_hash('test123')
  print(hashed_password)
