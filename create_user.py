import os
from getpass import getpass
import pymysql
from dotenv import load_dotenv
from werkzeug.security import generate_password_hash

load_dotenv()
def main():
    print("DENTAL CLINIC - CREATE STAFF ACCOUNT")
    username=input("Username: ").strip()
    full_name=input("Full name: ").strip()
    role=input("Role (Admin/Dentist/Receptionist): ").strip().title()
    if role not in ("Admin","Dentist","Receptionist"):
        print("Invalid role."); return
    password=input("Password (minimum 8 characters): ")
    if not username or not full_name or len(password)<8:
        print("Complete all fields. Password must be at least 8 characters."); return
    try:
        conn=pymysql.connect(host=os.getenv("DB_HOST","127.0.0.1"),
          user=os.getenv("DB_USER","root"),password=os.getenv("DB_PASSWORD",""),
          database=os.getenv("DB_NAME","dental_clinic_db"),charset="utf8mb4",autocommit=False)
        with conn.cursor() as cur:
            cur.execute("INSERT INTO users(username,password_hash,full_name,role) VALUES(%s,%s,%s,%s)",
                        (username,generate_password_hash(password),full_name,role))
        conn.commit(); conn.close()
        print("Account created successfully.")
    except pymysql.err.IntegrityError:
        print("That username already exists.")
    except pymysql.MySQLError as e:
        print("Database error:",e)
if __name__=="__main__":main()
