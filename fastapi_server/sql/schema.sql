-- ParkKeys schema (from IT 108) used by the FastAPI backend. Run in a TEST database.
CREATE TABLE IF NOT EXISTS users (
  user_id serial PRIMARY KEY,
  full_name text NOT NULL,
  email text UNIQUE NOT NULL,
  password_hash text NOT NULL,
  role text NOT NULL CHECK (role IN ('admin','user','driver'))
);
CREATE TABLE IF NOT EXISTS drivers (
  driver_id serial PRIMARY KEY,
  user_id int UNIQUE REFERENCES users,
  plate_number text UNIQUE NOT NULL,
  vehicle_type text,
  is_active boolean DEFAULT false      -- false = waiting for admin approval or suspended
);
CREATE TABLE IF NOT EXISTS queue_entries (
  queue_id serial PRIMARY KEY,
  terminal_id int NOT NULL,
  driver_id int NOT NULL REFERENCES drivers,
  queue_position int NOT NULL,
  status text NOT NULL DEFAULT 'WAITING' CHECK (status IN ('WAITING','DISPATCHED','CANCELLED')),
  joined_at timestamptz DEFAULT now()
);
-- a driver can wait in only one queue at a time
CREATE UNIQUE INDEX IF NOT EXISTS one_waiting_entry_per_driver ON queue_entries(driver_id) WHERE status = 'WAITING';
CREATE TABLE IF NOT EXISTS ride_requests (
  request_id serial PRIMARY KEY,
  user_id int NOT NULL REFERENCES users,
  terminal_id int NOT NULL,
  queue_id int REFERENCES queue_entries,
  status text NOT NULL DEFAULT 'PENDING' CHECK (status IN ('PENDING','ASSIGNED','CANCELLED')),
  requested_at timestamptz DEFAULT now()
);
CREATE TABLE IF NOT EXISTS demand_predictions (
  prediction_id serial PRIMARY KEY,
  terminal_id int NOT NULL,
  predicted_for timestamptz NOT NULL,
  predicted_demand int NOT NULL,
  model_version text NOT NULL
);
