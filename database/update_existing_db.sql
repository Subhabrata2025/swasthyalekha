USE clinic_db;

ALTER TABLE patients ADD COLUMN is_registered TINYINT DEFAULT 0;
ALTER TABLE patients ADD COLUMN registered_on DATETIME NULL;

ALTER TABLE appointments ADD COLUMN appointment_no VARCHAR(30) UNIQUE;
ALTER TABLE appointments ADD COLUMN registered_on DATE NULL;

CREATE TABLE IF NOT EXISTS doctor_master(id INT AUTO_INCREMENT PRIMARY KEY,doctor_name VARCHAR(255),is_active TINYINT DEFAULT 1);
CREATE TABLE IF NOT EXISTS post_office_master(id INT AUTO_INCREMENT PRIMARY KEY,post_office_name VARCHAR(255),is_active TINYINT DEFAULT 1);
CREATE TABLE IF NOT EXISTS district_master(id INT AUTO_INCREMENT PRIMARY KEY,district_name VARCHAR(255),is_active TINYINT DEFAULT 1);
CREATE TABLE IF NOT EXISTS state_master(id INT AUTO_INCREMENT PRIMARY KEY,state_name VARCHAR(255),is_active TINYINT DEFAULT 1);

INSERT IGNORE INTO doctor_master(id,doctor_name) VALUES(1,'DR. A.K. DASGUPTA'),(2,'DR. S. MUKHERJEE');
INSERT IGNORE INTO post_office_master(id,post_office_name) VALUES(1,'Kolkata GPO'),(2,'Ballygunge'),(3,'Salt Lake');
INSERT IGNORE INTO district_master(id,district_name) VALUES(1,'Kolkata'),(2,'Howrah'),(3,'North 24 Parganas');
INSERT IGNORE INTO state_master(id,state_name) VALUES(1,'West Bengal'),(2,'Odisha'),(3,'Bihar');


ALTER TABLE test_reports ADD COLUMN advised_test_id INT NULL;
ALTER TABLE test_reports ADD COLUMN normal_range TEXT;
ALTER TABLE test_reports ADD COLUMN file_name VARCHAR(255);
ALTER TABLE test_reports ADD COLUMN created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP;

CREATE TABLE IF NOT EXISTS upload_test_reports_placeholder(id INT);
