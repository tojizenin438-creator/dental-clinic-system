SMILECARE DENTAL CLINIC MANAGEMENT SYSTEM
Python Flask + MySQL (XAMPP) | VS Code

FEATURES
- Professional modern dashboard
- Role-based login: Admin, Dentist, Receptionist
- Patient profiles and patient history
- Appointment scheduling and status updates
- Basic tooth chart, teeth 1 to 32
- Dentist prescription records
- Payment recording and printable receipts
- Admin reports by date range

WINDOWS SETUP
1. Install Python 3.10+ and XAMPP.
2. Start MySQL in XAMPP Control Panel.
3. Open http://localhost/phpmyadmin
4. Click Import, choose schema.sql in this folder, then click Go.
5. Open this extracted folder in VS Code.
6. VS Code > Terminal > New Terminal.
7. Run:
   py -m venv .venv
   .venv\Scripts\activate
   py -m pip install -r requirements.txt
8. Open .env. Default XAMPP settings:
   DB_HOST=127.0.0.1
   DB_USER=root
   DB_PASSWORD=
   DB_NAME=dental_clinic_db
   If your MySQL root user has a password, put it after DB_PASSWORD=.
9. Create the first Admin account:
   py create_user.py
   Enter role exactly as Admin.
10. Create other staff accounts by running py create_user.py again and choosing Dentist or Receptionist.
11. Start the app:
   py app.py
12. Visit http://127.0.0.1:5000

ROLE ACCESS
Admin: dashboard, patients, appointments, dental chart, prescriptions, payments/receipts, reports.
Dentist: dashboard, patients/history, appointments, dental chart, prescriptions.
Receptionist: dashboard, patients/history, appointments, payments/receipts.

IMPORTANT NOTES
- Run schema.sql once in phpMyAdmin before running the app.
- Apache is not required for Flask itself; MySQL must be running. phpMyAdmin may use Apache.
- This is an educational starter application. The tooth chart is a basic record grid and is not a diagnostic aid.
- Prescription content must be entered and checked by a licensed/authorized dentist.
- Before real clinic use, implement CSRF protection, audit logs, secure session settings, encrypted backups,
  detailed access policies, HTTPS deployment, and a privacy/security review. Patient information is sensitive.
- Do not deploy Flask debug mode or the default root/blank-password database configuration publicly.
