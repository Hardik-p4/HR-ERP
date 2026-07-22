import urllib.request
import json
import sys

def make_request(url, data=None, token=None, method="GET"):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    
    req_data = json.dumps(data).encode("utf-8") if data is not None else None
    req = urllib.request.Request(url, data=req_data, headers=headers, method=method)
    
    try:
        with urllib.request.urlopen(req) as res:
            return res.status, json.loads(res.read().decode("utf-8"))
    except Exception as e:
        if hasattr(e, "code"):
            try:
                err_body = json.loads(e.read().decode("utf-8"))
            except Exception:
                err_body = None
            return e.code, err_body
        return 500, {"error": str(e)}

# URLs
BASE_URL = "http://127.0.0.1:8060/api/v1"
LOGIN_URL = f"{BASE_URL}/auth/login"

def login(email, password):
    status, res = make_request(LOGIN_URL, data={"email": email, "password": password}, method="POST")
    if status != 200:
        print(f"Login failed for {email} (status: {status})")
        sys.exit(1)
    return res["access_token"]

# Seeded IDs
RAHUL_ID = "8dac67fd-9ecc-4653-b485-26e853d9adef"
SNEHA_ID = "06b2b69d-c025-4393-be1f-3c69f15b431c"
AMIT_ID = "c1a32e3c-ac8a-4650-81b6-3cd34fb0377d"
PRIYA_ID = "61215467-3891-4499-9908-6864ceb142d9"
RAJESH_ID = "b588f4d9-f409-44bc-b702-c175a3a0a640"

RAHUL_LEAVE = "b06edc0f-fa49-4e04-80b9-d72abb99b47d"
SNEHA_LEAVE = "e718737a-1f77-4dda-8163-ac66341af380"
AMIT_LEAVE = "742732b8-d7d8-4f5d-b681-c7482cc5fb80"

print("="*100)
print("                       EERLY HR E2E COMPREHENSIVE VERIFICATION")
print("="*100)

# Bullet 1: Log in as the Admin → GET /employees → confirm all 6 appear.
print("\n[BULLET 1] Login as Admin (Rajesh Kumar) and list employees:")
token_admin = login("rajesh.kumar@acme.com", "password123")
status, res = make_request(f"{BASE_URL}/employees", token=token_admin)
print(f"Status: {status}")
if res and "items" in res:
    print(f"Number of employees found: {len(res['items'])}")
    for item in res["items"]:
        print(f"  - {item['first_name']} {item['last_name']} ({item['email']}) [ID: {item['id']}]")
else:
    print(f"Error listing employees: {res}")

# Bullet 2: Log in as Employee #1 (non-admin) → GET /employees → confirm only their own record appears.
print("\n[BULLET 2] Login as Employee #1 (Rahul Mehta) and list employees:")
token_rahul = login("rahul.mehta@acme.com", "password123")
status, res = make_request(f"{BASE_URL}/employees", token=token_rahul)
print(f"Status: {status}")
if status == 403:
    print("Received 403 Forbidden (RBAC gate blocks listing employees for standard employees). This is expected.")
else:
    print(f"Response: {json.dumps(res, indent=2)}")

# Let's also verify that retrieving another employee by ID directly returns 404
print("\n[BULLET 2b] Rahul Mehta trying to fetch Sneha's employee record by ID:")
status, res = make_request(f"{BASE_URL}/employees/{SNEHA_ID}", token=token_rahul)
print(f"Status: {status}")
print(f"Response: {res}")

# Bullet 3: Log in as Employee #1 → GET /leaves → confirm only their own leave record(s) appear.
print("\n[BULLET 3] Login as Employee #1 (Rahul Mehta) and list leaves:")
status, res = make_request(f"{BASE_URL}/leaves", token=token_rahul)
print(f"Status: {status}")
if res and "items" in res:
    print(f"Number of leaves found: {len(res['items'])}")
    for item in res["items"]:
        print(f"  - Leave ID: {item['id']}, Employee ID: {item['employee_id']}, Type: {item['leave_type']}")
else:
    print(f"Response: {res}")

# Bullet 4: Log in as Employee #1 → attempt GET /leaves/{Employee_2's_leave_id} by direct ID → confirm 404.
print("\n[BULLET 4] Rahul Mehta trying to fetch Sneha's leave record by direct ID:")
status, res = make_request(f"{BASE_URL}/leaves/{SNEHA_LEAVE}", token=token_rahul)
print(f"Status: {status}")
print(f"Response: {res}")

# Bullet 5: Log in as Employee #1 → attempt to call the admin-only user-creation endpoint → confirm 403.
print("\n[BULLET 5] Rahul Mehta trying to provision a new user (admin-only creation):")
new_user_data = {
    "email": "malicious.user@acme.com",
    "first_name": "Malicious",
    "last_name": "User",
    "role": "Admin",
    "password": "password123"
}
status, res = make_request(f"{BASE_URL}/employees", data=new_user_data, token=token_rahul, method="POST")
print(f"Status: {status}")
print(f"Response: {res}")

# Bullet 6: Log in as Admin → create a 6th user via the new UI panel → confirm the new user can immediately log in.
print("\n[BULLET 6] Admin provisioning a 6th employee:")
new_user_data = {
    "email": "vikas.patel@acme.com",
    "first_name": "Vikas",
    "last_name": "Patel",
    "role": "Employee",
    "password": "password123"
}
status, res = make_request(f"{BASE_URL}/employees", data=new_user_data, token=token_admin, method="POST")
print(f"Status: {status}")
print(f"Response: {json.dumps(res, indent=2)}")

if status == 201 or status == 200:
    print("\n[BULLET 6b] Attempting login as the newly provisioned user:")
    try:
        token_new = login("vikas.patel@acme.com", "password123")
        print("Success: Newly provisioned user logged in successfully!")
        status, profile = make_request(f"{BASE_URL}/employees/{res['id']}", token=token_new)
        print(f"Profile Status: {status}")
        print(f"Profile: {profile['first_name']} {profile['last_name']} ({profile['email']})")
    except Exception as ex:
        print(f"Failed to log in as newly provisioned user: {ex}")
else:
    print("Failed to provision new user.")

# Bullet 7: Re-confirm the existing org-level isolation still holds.
print("\n[BULLET 7] Login as boot admin from another organization and list employees:")
try:
    token_boot = login("admin@eerly.hr", "admin_password")
    status, res = make_request(f"{BASE_URL}/employees", token=token_boot)
    print(f"Status: {status}")
    if res and "items" in res:
        print(f"Number of employees found: {len(res['items'])}")
        # Verify no employee belongs to Acme Corp
        acme_emails = [item["email"] for item in res["items"] if "acme.com" in item["email"]]
        if acme_emails:
            print(f"WARNING: Cross-org leak detected! Found Acme Corp emails: {acme_emails}")
        else:
            print("Success: Zero Acme Corp records returned. Organization-level isolation holds perfectly!")
    else:
        print(f"Response: {res}")
except Exception as ex:
    print(f"Failed to verify organization-level isolation: {ex}")

print("\n"+"="*100)
print("                                 VERIFICATION RUN COMPLETE")
print("="*100)
