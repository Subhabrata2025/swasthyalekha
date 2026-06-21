CREATE DATABASE IF NOT EXISTS clinic_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE clinic_db;

DROP TABLE IF EXISTS advise_given, medicines_prescribed, diet_advised, tests_advised, diagnoses, allergies_noted, clinical_findings, past_histories, chief_complaints, test_reports, clinical_visits, appointments, patients, doctors;
DROP TABLE IF EXISTS complain_master, history_master, finding_master, diagnosis_master, test_master, diet_master, allergy_master, medicine_master, advise_master, doctor_master, post_office_master, district_master, state_master;

CREATE TABLE doctors(id INT AUTO_INCREMENT PRIMARY KEY,name VARCHAR(150),specialization VARCHAR(150),qualification VARCHAR(150),registration_no VARCHAR(80),phone VARCHAR(50),email VARCHAR(150),username VARCHAR(80),password VARCHAR(80),clinic_name VARCHAR(200),clinic_address TEXT,is_admin TINYINT DEFAULT 0,is_active TINYINT DEFAULT 1);

CREATE TABLE patients(id INT AUTO_INCREMENT PRIMARY KEY,registration_no VARCHAR(30) UNIQUE,name VARCHAR(150),dob DATE,age INT,gender VARCHAR(20),mobile VARCHAR(30),email VARCHAR(150),address TEXT,post_office VARCHAR(100),district VARCHAR(100),state VARCHAR(100),pincode VARCHAR(20),height VARCHAR(20),weight VARCHAR(20),bp VARCHAR(30),pulse VARCHAR(20),temp VARCHAR(20),registered_by INT,is_registered TINYINT DEFAULT 0,registered_on DATETIME NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

CREATE TABLE appointments(id INT AUTO_INCREMENT PRIMARY KEY,appointment_no VARCHAR(30) UNIQUE,patient_id INT,doctor_id INT,appointment_date DATE,appointment_time TIME,slot VARCHAR(50),reason TEXT,status VARCHAR(50),booked_by VARCHAR(50),registered_on DATE NULL,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);

CREATE TABLE clinical_visits(id INT AUTO_INCREMENT PRIMARY KEY,patient_id INT,doctor_id INT,visit_date DATE,visit_time TIME,height VARCHAR(20),weight VARCHAR(20),bp VARCHAR(30),pulse VARCHAR(20),temp VARCHAR(20),notes TEXT,created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE chief_complaints(id INT AUTO_INCREMENT PRIMARY KEY,visit_id INT,patient_id INT,complaint VARCHAR(255),duration VARCHAR(100));
CREATE TABLE past_histories(id INT AUTO_INCREMENT PRIMARY KEY,visit_id INT,patient_id INT,history VARCHAR(255));
CREATE TABLE clinical_findings(id INT AUTO_INCREMENT PRIMARY KEY,visit_id INT,patient_id INT,finding VARCHAR(255));
CREATE TABLE allergies_noted(id INT AUTO_INCREMENT PRIMARY KEY,visit_id INT,patient_id INT,allergy VARCHAR(255));
CREATE TABLE diagnoses(id INT AUTO_INCREMENT PRIMARY KEY,visit_id INT,patient_id INT,diagnosis VARCHAR(255),comment TEXT);
CREATE TABLE tests_advised(id INT AUTO_INCREMENT PRIMARY KEY,visit_id INT,patient_id INT,test_name VARCHAR(255),comment TEXT,reminder_date DATE);
CREATE TABLE diet_advised(id INT AUTO_INCREMENT PRIMARY KEY,visit_id INT,patient_id INT,diet VARCHAR(255));
CREATE TABLE advise_given(id INT AUTO_INCREMENT PRIMARY KEY,visit_id INT,patient_id INT,advice VARCHAR(255));
CREATE TABLE medicines_prescribed(id INT AUTO_INCREMENT PRIMARY KEY,visit_id INT,patient_id INT,medicine_name VARCHAR(255),dosage VARCHAR(100),schedule_time VARCHAR(100),duration VARCHAR(100),frequency VARCHAR(100),composition TEXT,reminder_enabled TINYINT DEFAULT 0);
CREATE TABLE test_reports(
id INT AUTO_INCREMENT PRIMARY KEY,
patient_id INT,
advised_test_id INT NULL,
test_name VARCHAR(255),
result TEXT,
normal_range TEXT,
remarks TEXT,
is_abnormal TINYINT,
report_date DATE,
uploaded_by VARCHAR(50),
file_name VARCHAR(255),
created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE complain_master(id INT AUTO_INCREMENT PRIMARY KEY,complaint_name VARCHAR(255),is_active TINYINT DEFAULT 1);
CREATE TABLE history_master(id INT AUTO_INCREMENT PRIMARY KEY,history_text VARCHAR(255),is_active TINYINT DEFAULT 1);
CREATE TABLE finding_master(id INT AUTO_INCREMENT PRIMARY KEY,finding_text VARCHAR(255),is_active TINYINT DEFAULT 1);
CREATE TABLE diagnosis_master(id INT AUTO_INCREMENT PRIMARY KEY,diagnosis_name VARCHAR(255),is_active TINYINT DEFAULT 1);
CREATE TABLE test_master(id INT AUTO_INCREMENT PRIMARY KEY,test_name VARCHAR(255),is_active TINYINT DEFAULT 1);
CREATE TABLE diet_master(id INT AUTO_INCREMENT PRIMARY KEY,diet_text VARCHAR(255),is_active TINYINT DEFAULT 1);
CREATE TABLE allergy_master(id INT AUTO_INCREMENT PRIMARY KEY,allergy_name VARCHAR(255),is_active TINYINT DEFAULT 1);
CREATE TABLE medicine_master(id INT AUTO_INCREMENT PRIMARY KEY,medicine_name VARCHAR(255),is_active TINYINT DEFAULT 1);
CREATE TABLE advise_master(id INT AUTO_INCREMENT PRIMARY KEY,advice_text VARCHAR(255),is_active TINYINT DEFAULT 1);
CREATE TABLE doctor_master(id INT AUTO_INCREMENT PRIMARY KEY,doctor_name VARCHAR(255),is_active TINYINT DEFAULT 1);
CREATE TABLE post_office_master(id INT AUTO_INCREMENT PRIMARY KEY,post_office_name VARCHAR(255),is_active TINYINT DEFAULT 1);
CREATE TABLE district_master(id INT AUTO_INCREMENT PRIMARY KEY,district_name VARCHAR(255),is_active TINYINT DEFAULT 1);
CREATE TABLE state_master(id INT AUTO_INCREMENT PRIMARY KEY,state_name VARCHAR(255),is_active TINYINT DEFAULT 1);

INSERT INTO doctors(name,specialization,qualification,registration_no,phone,email,username,password,clinic_name,clinic_address,is_admin)
VALUES('DR. A.K. DASGUPTA','Ophthalmology','MS Ophthalmology','REG001','9999999999','doctor@clinic.local','admin','Admin@123','Clinic Appointment Software','Kolkata',1);

INSERT INTO complain_master(complaint_name) VALUES('Chief Complaint'),('Pain'),('Redness'),('Watering');
INSERT INTO history_master(history_text) VALUES('Diabetes'),('Hypertension'),('Asthma');
INSERT INTO finding_master(finding_text) VALUES('Clinical Finding'),('Congestion'),('Corneal opacity');
INSERT INTO diagnosis_master(diagnosis_name) VALUES('Conjunctivitis'),('Cataract'),('Dry Eye');
INSERT INTO test_master(test_name) VALUES('ECG ELECTROCARDIOGRAM'),('Chest X-Ray'),('IOP'),('OCT');
INSERT INTO diet_master(diet_text) VALUES('Normal Diet'),('Diabetic Diet');
INSERT INTO allergy_master(allergy_name) VALUES('Penicillin'),('Sulfa');
INSERT INTO medicine_master(medicine_name) VALUES('Moxifloxacin Eye Drop'),('Lubricant Eye Drop');
INSERT INTO advise_master(advice_text) VALUES('Follow up after 7 days'),('Avoid rubbing eyes');

INSERT INTO doctor_master(doctor_name) VALUES('DR. A.K. DASGUPTA'),('DR. S. MUKHERJEE');
INSERT INTO post_office_master(post_office_name) VALUES('Kolkata GPO'),('Ballygunge'),('Salt Lake');
INSERT INTO district_master(district_name) VALUES('Kolkata'),('Howrah'),('North 24 Parganas');
INSERT INTO state_master(state_name) VALUES('West Bengal'),('Odisha'),('Bihar');
