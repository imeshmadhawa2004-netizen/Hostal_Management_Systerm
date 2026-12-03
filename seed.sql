USE hostel_maintenance_db;

INSERT IGNORE INTO hostels (name,address) VALUES
('North Hall','University North Campus'),
('South Hall','University South Campus');

INSERT IGNORE INTO blocks (hostel_id,name) VALUES
(1,'A'),(1,'B'),(2,'C'),(2,'D');

INSERT IGNORE INTO rooms (block_id,room_number) VALUES
(1,'101'),(1,'102'),(1,'201'),(1,'202'),
(2,'101'),(2,'102'),(3,'101'),(3,'201'),
(4,'101'),(4,'202');

INSERT IGNORE INTO categories (name,description) VALUES
('Ceiling Fans','Ceiling fan repairs'),('Lights and Bulbs','Lighting issues'),
('Chairs','Chair repair and replacement'),('Study Tables','Study table repairs'),
('Beds','Bed frame and mattress issues'),('Doors','Door and lock repairs'),
('Windows','Window and glass repairs'),('Water Taps','Tap and water outlet issues'),
('Toilets','Toilet and sanitary repairs'),('Electrical Equipment','Electrical equipment issues'),
('Plumbing Issues','General plumbing issues'),('Other Issues','Other maintenance issues');
