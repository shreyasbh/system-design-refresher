-- Create users table
CREATE TABLE IF NOT EXISTS users (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100) NOT NULL
);

-- Seed with 10,000 random users
INSERT INTO users (name)
SELECT 'user_' || generate_series(1, 10000);