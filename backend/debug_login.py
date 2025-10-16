  import asyncio
  from motor.motor_asyncio import AsyncIOMotorClient
  from app.utils.auth import verify_password

  async def debug_login():
      client = AsyncIOMotorClient('mongodb://localhost:27017')
      db = client['spring_of_knowledge']
      users = db.users

      # Check if the test user exists
      user = await users.find_one({'email': 'test@example.com'})
      if user:
          print(f'User found: {user["email"]}')
          print(f'Password field: {user.get("password", "No password field")}')

          # Test password verification
          password_valid = verify_password('secret', user['password'])
          print(f'Password verification result: {password_valid}')
      else:
          print('User not found')

      client.close()

  if __name__ == "__main__":
      asyncio.run(debug_login())
