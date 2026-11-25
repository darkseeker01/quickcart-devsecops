-- Runs once, on first initialisation of the postgres-data volume.
-- One database per service (database-per-service pattern on a shared server).
CREATE DATABASE users_db;
CREATE DATABASE products_db;
CREATE DATABASE orders_db;
CREATE DATABASE payments_db;
CREATE DATABASE notifications_db;
