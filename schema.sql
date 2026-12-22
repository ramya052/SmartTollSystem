-- Smart Toll System database
-- Run this once on a new computer. If smart_toll_db already exists,
-- it stops with an error and changes nothing.

CREATE DATABASE smart_toll_db CHARACTER SET utf8mb4;
USE smart_toll_db;

CREATE TABLE owners (
    owner_id INT AUTO_INCREMENT PRIMARY KEY,
    full_name VARCHAR(100) NOT NULL,
    email VARCHAR(150) NOT NULL UNIQUE,
    phone VARCHAR(20) NOT NULL UNIQUE,
    address VARCHAR(255) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE vehicles (
    vehicle_id INT AUTO_INCREMENT PRIMARY KEY,
    owner_id INT NOT NULL,
    vehicle_number VARCHAR(20) NOT NULL UNIQUE,
    vehicle_type ENUM('Car','Bike','Bus','Truck','Van') NOT NULL,
    model VARCHAR(100),
    FOREIGN KEY (owner_id) REFERENCES owners(owner_id)
);

CREATE TABLE rfid_cards (
    card_id INT AUTO_INCREMENT PRIMARY KEY,
    vehicle_id INT NOT NULL UNIQUE,
    rfid_uid VARCHAR(50) NOT NULL UNIQUE,
    balance DECIMAL(10,2) NOT NULL DEFAULT 0,
    card_status ENUM('ACTIVE','BLOCKED','EXPIRED') NOT NULL DEFAULT 'ACTIVE',
    FOREIGN KEY (vehicle_id) REFERENCES vehicles(vehicle_id)
);

CREATE TABLE recharges (
    recharge_id INT AUTO_INCREMENT PRIMARY KEY,
    card_id INT NOT NULL,
    recharge_amount DECIMAL(10,2) NOT NULL,
    payment_mode ENUM('ONLINE','UPI','CASH') NOT NULL DEFAULT 'ONLINE',
    recharge_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (card_id) REFERENCES rfid_cards(card_id)
);

CREATE TABLE toll_gates (
    gate_id INT AUTO_INCREMENT PRIMARY KEY,
    gate_name VARCHAR(100) NOT NULL UNIQUE,
    gate_status ENUM('ACTIVE','INACTIVE') NOT NULL DEFAULT 'ACTIVE'
);

CREATE TABLE toll_rates (
    rate_id INT AUTO_INCREMENT PRIMARY KEY,
    gate_id INT NOT NULL,
    vehicle_type ENUM('Car','Bike','Bus','Truck','Van') NOT NULL,
    toll_amount DECIMAL(10,2) NOT NULL,
    UNIQUE (gate_id, vehicle_type),
    FOREIGN KEY (gate_id) REFERENCES toll_gates(gate_id)
);

CREATE TABLE toll_transactions (
    transaction_id INT AUTO_INCREMENT PRIMARY KEY,
    card_id INT NOT NULL,
    vehicle_id INT NOT NULL,
    gate_id INT NOT NULL,
    toll_amount DECIMAL(10,2) NOT NULL,
    payment_status ENUM('SUCCESS','FAILED') NOT NULL,
    transaction_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (card_id) REFERENCES rfid_cards(card_id),
    FOREIGN KEY (vehicle_id) REFERENCES vehicles(vehicle_id),
    FOREIGN KEY (gate_id) REFERENCES toll_gates(gate_id)
);

-- Sample gates and rates (made-up values, change them as you like)
INSERT INTO toll_gates (gate_name) VALUES ('Gate 1'), ('Gate 2');

INSERT INTO toll_rates (gate_id, vehicle_type, toll_amount)
SELECT g.gate_id, r.vehicle_type, r.toll_amount
FROM toll_gates g
CROSS JOIN (
    SELECT 'Bike' AS vehicle_type, 20 AS toll_amount
    UNION ALL SELECT 'Car', 50
    UNION ALL SELECT 'Van', 70
    UNION ALL SELECT 'Bus', 120
    UNION ALL SELECT 'Truck', 150
) r;
