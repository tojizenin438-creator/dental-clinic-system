CREATE DATABASE IF NOT EXISTS dental_clinic_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE dental_clinic_db;

CREATE TABLE IF NOT EXISTS users (
 id INT AUTO_INCREMENT PRIMARY KEY,
 username VARCHAR(60) NOT NULL UNIQUE,
 password_hash VARCHAR(255) NOT NULL,
 full_name VARCHAR(120) NOT NULL,
 role ENUM('Admin','Dentist','Receptionist') NOT NULL DEFAULT 'Receptionist',
 is_active TINYINT(1) NOT NULL DEFAULT 1,
 created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS patients (
 id INT AUTO_INCREMENT PRIMARY KEY,
 patient_code VARCHAR(30) UNIQUE,
 first_name VARCHAR(80) NOT NULL,
 last_name VARCHAR(80) NOT NULL,
 birth_date DATE NULL,
 gender ENUM('Male','Female','Other') NULL,
 phone VARCHAR(30),
 email VARCHAR(120),
 address TEXT,
 medical_alerts TEXT,
 created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
 INDEX idx_patient_name(last_name, first_name)
);

CREATE TABLE IF NOT EXISTS treatments (
 id INT AUTO_INCREMENT PRIMARY KEY,
 name VARCHAR(120) NOT NULL,
 description TEXT,
 fee DECIMAL(10,2) NOT NULL DEFAULT 0,
 created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS appointments (
 id INT AUTO_INCREMENT PRIMARY KEY,
 patient_id INT NOT NULL,
 appointment_date DATE NOT NULL,
 appointment_time TIME NOT NULL,
 dentist_id INT NULL,
 reason VARCHAR(255),
 status ENUM('Scheduled','Confirmed','Completed','Cancelled','No-show') NOT NULL DEFAULT 'Scheduled',
 created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
 FOREIGN KEY(patient_id) REFERENCES patients(id) ON DELETE CASCADE,
 FOREIGN KEY(dentist_id) REFERENCES users(id) ON DELETE SET NULL,
 INDEX idx_appointment_date(appointment_date)
);

CREATE TABLE IF NOT EXISTS dental_chart (
 id INT AUTO_INCREMENT PRIMARY KEY,
 patient_id INT NOT NULL,
 tooth_number TINYINT UNSIGNED NOT NULL,
 condition_text VARCHAR(255) NOT NULL,
 notes TEXT,
 updated_by INT NULL,
 updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
 UNIQUE KEY uq_patient_tooth(patient_id,tooth_number),
 FOREIGN KEY(patient_id) REFERENCES patients(id) ON DELETE CASCADE,
 FOREIGN KEY(updated_by) REFERENCES users(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS prescriptions (
 id INT AUTO_INCREMENT PRIMARY KEY,
 patient_id INT NOT NULL,
 dentist_id INT NOT NULL,
 medication VARCHAR(160) NOT NULL,
 dosage VARCHAR(120) NOT NULL,
 frequency VARCHAR(120) NOT NULL,
 duration VARCHAR(120),
 instructions TEXT,
 prescribed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
 FOREIGN KEY(patient_id) REFERENCES patients(id) ON DELETE CASCADE,
 FOREIGN KEY(dentist_id) REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS payments (
 id INT AUTO_INCREMENT PRIMARY KEY,
 patient_id INT NOT NULL,
 appointment_id INT NULL,
 amount DECIMAL(10,2) NOT NULL,
 payment_method ENUM('Cash','GCash','Card','Bank Transfer') NOT NULL DEFAULT 'Cash',
 description VARCHAR(255),
 received_by INT NULL,
 payment_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
 FOREIGN KEY(patient_id) REFERENCES patients(id) ON DELETE CASCADE,
 FOREIGN KEY(appointment_id) REFERENCES appointments(id) ON DELETE SET NULL,
 FOREIGN KEY(received_by) REFERENCES users(id) ON DELETE SET NULL
);
