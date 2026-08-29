import requests
import json

BASE_URL = "http://127.0.0.1:8000"


# ---------------------------
# 1. HEALTH CHECK
# ---------------------------
def test_health():
    try:
        res = requests.get(f"{BASE_URL}/health")
        print("\n[HEALTH CHECK]")
        print(f"Status Code: {res.status_code}")
        try:
            print(res.json())
        except:
            print(f"Response Text: {res.text[:200]}...")
    except Exception as e:
        print(f"\n[HEALTH CHECK] Error: {e}")


# ---------------------------
# 2. DATABASE TEST
# ---------------------------
def test_db():
    try:
        res = requests.get(f"{BASE_URL}/db-test")
        print("\n[DB TEST]")
        print(f"Status Code: {res.status_code}")
        try:
            print(res.json())
        except:
            print(f"Response Text: {res.text[:200]}...")
    except Exception as e:
        print(f"\n[DB TEST] Error: {e}")


# ---------------------------
# 3. CREATE USER
# ---------------------------
def create_user():
    payload = {
        "name": "John Doe",
        "nic": "123456789V",
        "dob": "1995-05-10",
        "email": "john@test.com",
        "bank_acc_no": "ACC001"
    }

    try:
        res = requests.post(f"{BASE_URL}/users/", json=payload)
        print("\n[CREATE USER]")
        print(f"Status Code: {res.status_code}")
        try:
            print(res.json())
            return res.json()
        except:
            print(f"Response Text: {res.text[:200]}...")
            return None
    except Exception as e:
        print(f"\n[CREATE USER] Error: {e}")
        return None


# ---------------------------
# 4. GET ALL USERS
# ---------------------------
def get_users():
    try:
        res = requests.get(f"{BASE_URL}/users/")
        print("\n[GET USERS]")
        print(f"Status Code: {res.status_code}")
        try:
            print(res.json())
            return res.json()
        except:
            print(f"Response Text: {res.text[:200]}...")
            return None
    except Exception as e:
        print(f"\n[GET USERS] Error: {e}")
        return None


# ---------------------------
# 5. GET SINGLE USER
# ---------------------------
def get_user(user_id=1):
    try:
        res = requests.get(f"{BASE_URL}/users/{user_id}")
        print("\n[GET USER]")
        print(f"Status Code: {res.status_code}")
        try:
            print(res.json())
            return res.json()
        except:
            print(f"Response Text: {res.text[:200]}...")
            return None
    except Exception as e:
        print(f"\n[GET USER] Error: {e}")
        return None


# ---------------------------
# 6. UPDATE USER
# ---------------------------
def update_user(user_id=1):
    payload = {
        "name": "John Updated",
        "email": "john.updated@test.com",
        "status": "Inactive"
    }
    
    try:
        res = requests.put(f"{BASE_URL}/users/{user_id}", json=payload)
        print("\n[UPDATE USER]")
        print(f"Status Code: {res.status_code}")
        try:
            print(res.json())
            return res.json()
        except:
            print(f"Response Text: {res.text[:200]}...")
            return None
    except Exception as e:
        print(f"\n[UPDATE USER] Error: {e}")
        return None


# ---------------------------
# 7. DELETE USER
# ---------------------------
def delete_user(user_id=1):
    try:
        res = requests.delete(f"{BASE_URL}/users/{user_id}")
        print("\n[DELETE USER]")
        print(f"Status Code: {res.status_code}")
        try:
            print(res.json())
            return res.json()
        except:
            print(f"Response Text: {res.text[:200]}...")
            return None
    except Exception as e:
        print(f"\n[DELETE USER] Error: {e}")
        return None


# ---------------------------
# 8. SERVER CONNECTION TEST
# ---------------------------
def test_server_connection():
    """Test if the server is running and accessible"""
    print("\n" + "="*50)
    print("TESTING SERVER CONNECTION")
    print("="*50)
    
    try:
        # Try to connect to the server
        res = requests.get(f"{BASE_URL}/", timeout=5)
        print(f"✅ Server is running (Status: {res.status_code})")
        print(f"Response type: {res.headers.get('content-type', 'Unknown')}")
        return True
    except requests.exceptions.ConnectionError:
        print("❌ Cannot connect to server!")
        print(f"   Make sure the server is running at {BASE_URL}")
        print("   Run: uvicorn app.main:app --reload")
        return False
    except requests.exceptions.Timeout:
        print("❌ Connection timed out!")
        return False
    except Exception as e:
        print(f"❌ Unexpected error: {e}")
        return False


# ---------------------------
# 9. AVAILABLE ENDPOINTS TEST
# ---------------------------
def test_available_endpoints():
    """Test which endpoints are actually available"""
    print("\n" + "="*50)
    print("CHECKING AVAILABLE ENDPOINTS")
    print("="*50)
    
    endpoints = [
        ("/", "Root"),
        ("/health", "Health"),
        ("/db-test", "Database Test"),
        ("/users/", "Users List"),
        ("/docs", "Swagger Docs"),
        ("/redoc", "ReDoc Docs"),
        ("/openapi.json", "OpenAPI Schema")
    ]
    
    for path, name in endpoints:
        try:
            res = requests.get(f"{BASE_URL}{path}", timeout=3)
            status = "✅" if res.status_code < 400 else "⚠️"
            print(f"{status} {name}: {path} - Status {res.status_code}")
        except Exception as e:
            print(f"❌ {name}: {path} - Error: {str(e)[:50]}")


# ---------------------------
# 10. COMPREHENSIVE TESTING
# ---------------------------
def run_comprehensive_tests():
    print("\n" + "="*50)
    print("RUNNING COMPREHENSIVE TESTS")
    print("="*50)
    
    # Test server connection first
    if not test_server_connection():
        print("\n❌ Cannot continue tests. Please start the server first.")
        return
    
    # Check available endpoints
    test_available_endpoints()
    
    # Test 1: Health Check
    test_health()
    
    # Test 2: Database Test
    test_db()
    
    # Test 3: Create multiple users
    print("\n" + "="*50)
    print("CREATING MULTIPLE USERS")
    print("="*50)
    
    users_to_create = [
        {
            "name": "Alice Smith",
            "nic": "987654321V",
            "dob": "1990-08-15",
            "email": "alice@test.com",
            "bank_acc_no": "ACC002"
        },
        {
            "name": "Bob Johnson",
            "nic": "456789123V",
            "dob": "1988-12-01",
            "email": "bob@test.com",
            "bank_acc_no": "ACC003"
        }
    ]
    
    created_users = []
    for user_data in users_to_create:
        try:
            res = requests.post(f"{BASE_URL}/users/", json=user_data)
            if res.status_code == 200 or res.status_code == 201:
                try:
                    created_users.append(res.json())
                    print(f"✅ Created: {res.json()}")
                except:
                    print(f"⚠️ Created but couldn't parse response: {res.text[:100]}")
            else:
                print(f"❌ Failed to create user: Status {res.status_code}")
        except Exception as e:
            print(f"❌ Error creating user: {e}")
    
    # Test 4: Get all users
    get_users()
    
    # Test 5: Get specific user
    if created_users:
        first_user_id = created_users[0].get('id')
        if first_user_id:
            get_user(first_user_id)
    
    # Test 6: Update user
    if created_users:
        user_to_update = created_users[0].get('id')
        if user_to_update:
            update_user(user_to_update)
    
    # Test 7: Get updated user
    if created_users:
        first_user_id = created_users[0].get('id')
        if first_user_id:
            get_user(first_user_id)
    
    # Test 8: Delete user
    if created_users:
        user_to_delete = created_users[0].get('id')
        if user_to_delete:
            delete_user(user_to_delete)
    
    # Test 9: Verify user was deleted
    if created_users:
        deleted_user_id = created_users[0].get('id')
        if deleted_user_id:
            res = requests.get(f"{BASE_URL}/users/{deleted_user_id}")
            print(f"\n[VERIFY DELETE] Status code: {res.status_code}")
            try:
                if res.status_code == 404:
                    print("✅ User successfully deleted")
                else:
                    print(f"Unexpected response: {res.json()}")
            except:
                print(f"Response: {res.text[:100]}...")
    
    # Test 10: Test non-existent user
    print("\n" + "="*50)
    print("TESTING NON-EXISTENT USER")
    print("="*50)
    try:
        res = requests.get(f"{BASE_URL}/users/99999")
        print(f"Status code: {res.status_code}")
        try:
            print(f"Response: {res.json()}")
        except:
            print(f"Response: {res.text[:100]}...")
    except Exception as e:
        print(f"Error: {e}")


# ---------------------------
# 11. ERROR HANDLING TESTS
# ---------------------------
def test_error_handling():
    print("\n" + "="*50)
    print("RUNNING ERROR HANDLING TESTS")
    print("="*50)
    
    # Test invalid user ID
    print("\n[TEST INVALID USER ID]")
    try:
        res = requests.get(f"{BASE_URL}/users/abc")
        print(f"Status code: {res.status_code}")
        try:
            print(f"Response: {res.json()}")
        except:
            print(f"Response: {res.text[:100]}...")
    except Exception as e:
        print(f"Error: {e}")
    
    # Test missing fields in user creation
    print("\n[TEST MISSING FIELDS]")
    invalid_payload = {
        "name": "Incomplete User"
    }
    try:
        res = requests.post(f"{BASE_URL}/users/", json=invalid_payload)
        print(f"Status code: {res.status_code}")
        try:
            print(f"Response: {res.json()}")
        except:
            print(f"Response: {res.text[:100]}...")
    except Exception as e:
        print(f"Error: {e}")
    
    # Test duplicate email
    print("\n[TEST DUPLICATE EMAIL]")
    duplicate_payload = {
        "name": "Duplicate User",
        "nic": "111111111V",
        "dob": "2000-01-01",
        "email": "john@test.com",  # Already exists
        "bank_acc_no": "ACC004"
    }
    try:
        res = requests.post(f"{BASE_URL}/users/", json=duplicate_payload)
        print(f"Status code: {res.status_code}")
        try:
            print(f"Response: {res.json()}")
        except:
            print(f"Response: {res.text[:100]}...")
    except Exception as e:
        print(f"Error: {e}")


# ---------------------------
# RUN ALL TESTS
# ---------------------------
if __name__ == "__main__":
    print("\n" + "="*50)
    print("STARTING TEST SUITE")
    print("="*50)
    print(f"Base URL: {BASE_URL}")
    print("Make sure your server is running!")
    print("="*50)
    
    # Check server first
    if test_server_connection():
        print("\n" + "="*50)
        print("RUNNING BASIC TESTS")
        print("="*50)
        
        # Basic tests
       # test_health()
        test_db()
        #created_user = create_user()
        get_users()
        #if created_user and 'id' in created_user:
        #    get_user(created_user['id'])
        #else:
        #    get_user(1)
        
        # Comprehensive tests
        run_comprehensive_tests()
        
        # Error handling tests
        test_error_handling()
        
        print("\n" + "="*50)
        print("ALL TESTS COMPLETED")
        print("="*50)
    else:
        print("\n" + "="*50)
        print("Please start your FastAPI server with:")
        print("uvicorn app.main:app --reload")
        print("="*50)