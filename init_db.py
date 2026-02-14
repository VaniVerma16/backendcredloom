#!/usr/bin/env python3
"""
Initialize Supabase database schema for CredLoom.
Run this once to set up all required tables.
"""

import os
import sys
from dotenv import load_dotenv
import httpx

load_dotenv()

# Initialize Supabase credentials
url = os.getenv("SUPABASE_URL")
key = os.getenv("SUPABASE_SERVICE_ROLE_KEY")

if not url or not key:
    raise RuntimeError("Missing SUPABASE_URL or SUPABASE_SERVICE_ROLE_KEY")

# Extract project ID from URL
project_id = url.split("//")[1].split(".")[0]
api_url = f"{url}/rest/v1"

# SQL to create all tables
sql_statements = """
CREATE TABLE IF NOT EXISTS users (
    id SERIAL PRIMARY KEY,
    primary_wallet VARCHAR(255) UNIQUE NOT NULL,
    username VARCHAR(255) UNIQUE,
    password_hash VARCHAR(255),
    email VARCHAR(255),
    status VARCHAR(50) DEFAULT 'active',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS wallets (
    id SERIAL PRIMARY KEY,
    wallet VARCHAR(255) UNIQUE NOT NULL,
    user_id INT REFERENCES users(id),
    chain_id INT DEFAULT 1,
    first_seen_ts TIMESTAMP,
    last_seen_ts TIMESTAMP,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS profiles (
    id SERIAL PRIMARY KEY,
    wallet VARCHAR(255) UNIQUE NOT NULL,
    user_id INT REFERENCES users(id),
    tier INT DEFAULT 1,
    tier_selected_at TIMESTAMP,
    display_handle VARCHAR(255),
    country_code VARCHAR(10),
    first_name VARCHAR(255),
    last_name VARCHAR(255),
    dob VARCHAR(255),
    country VARCHAR(255),
    tax_id VARCHAR(255),
    meta JSONB,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS verifications (
    id SERIAL PRIMARY KEY,
    wallet VARCHAR(255) NOT NULL,
    verification_type VARCHAR(100),
    status VARCHAR(50),
    provider VARCHAR(100),
    provider_id VARCHAR(255),
    proof_hash VARCHAR(500),
    score FLOAT,
    verified_at TIMESTAMP,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    expires_at TIMESTAMP
);

CREATE TABLE IF NOT EXISTS borrower_features (
    id SERIAL PRIMARY KEY,
    wallet VARCHAR(255) UNIQUE NOT NULL,
    credit_score INT,
    default_count INT DEFAULT 0,
    repayment_history FLOAT,
    total_borrowed FLOAT DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS credit_profiles (
    id SERIAL PRIMARY KEY,
    wallet VARCHAR(255) UNIQUE NOT NULL,
    tier INT DEFAULT 1,
    credit_score INT,
    risk_points INT DEFAULT 0,
    risk_state VARCHAR(50) DEFAULT 'healthy',
    max_borrow_amount FLOAT DEFAULT 0,
    max_loan_amount FLOAT DEFAULT 0,
    max_duration_days INT DEFAULT 30,
    grace_days INT DEFAULT 7,
    available_credit FLOAT DEFAULT 0,
    utilization_rate FLOAT DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS lender_profiles (
    id SERIAL PRIMARY KEY,
    wallet VARCHAR(255) UNIQUE NOT NULL,
    active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS insurer_profiles (
    id SERIAL PRIMARY KEY,
    wallet VARCHAR(255) UNIQUE NOT NULL,
    active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS liquidity_positions (
    id SERIAL PRIMARY KEY,
    provider_wallet VARCHAR(255) NOT NULL,
    role VARCHAR(50),
    chain_id INT DEFAULT 1,
    asset VARCHAR(50) DEFAULT 'ETH',
    amount_available FLOAT DEFAULT 0,
    amount_locked FLOAT DEFAULT 0,
    last_sync_block INT DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(provider_wallet, role, chain_id, asset)
);

CREATE TABLE IF NOT EXISTS loan_intents (
    id SERIAL PRIMARY KEY,
    borrower_wallet VARCHAR(255) NOT NULL,
    offer_id VARCHAR(255),
    amount FLOAT NOT NULL,
    duration_days INT,
    chosen_lender_wallet VARCHAR(255),
    chosen_insurer_wallet VARCHAR(255),
    apr_bps INT,
    premium_bps INT,
    status VARCHAR(50) DEFAULT 'created',
    expires_at TIMESTAMP,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS loans (
    id SERIAL PRIMARY KEY,
    loan_id VARCHAR(255) UNIQUE NOT NULL,
    borrower_wallet VARCHAR(255) NOT NULL,
    lender_wallet VARCHAR(255),
    insurer_wallet VARCHAR(255),
    principal FLOAT,
    interest_amount FLOAT,
    insurance_premium FLOAT,
    duration_days INT,
    status VARCHAR(50) DEFAULT 'active',
    grace_end_ts TIMESTAMP,
    tx_repay_hash VARCHAR(255),
    tx_default_hash VARCHAR(255),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS risk_actions (
    id SERIAL PRIMARY KEY,
    wallet VARCHAR(255) NOT NULL,
    action VARCHAR(100),
    reason TEXT,
    starts_at TIMESTAMP,
    ends_at TIMESTAMP,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS defaults_registry (
    id SERIAL PRIMARY KEY,
    wallet VARCHAR(255),
    loan_id VARCHAR(255),
    chain_id INT DEFAULT 1,
    principal FLOAT,
    default_ts TIMESTAMP,
    tx_hash VARCHAR(255),
    resolved BOOLEAN DEFAULT FALSE,
    resolution_ts TIMESTAMP,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS loan_events (
    id SERIAL PRIMARY KEY,
    type VARCHAR(100),
    loan_id VARCHAR(255),
    wallet VARCHAR(255),
    event_ts TIMESTAMP,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
"""

def init_database():
    """Initialize the database by executing SQL statements."""
    print("Initializing Supabase database schema...")
    print(f"Project: {project_id}")
    
    # Print instructions for manual setup
    print("\n" + "="*60)
    print("MANUAL SETUP INSTRUCTIONS")
    print("="*60)
    print(f"\n1. Go to: https://app.supabase.com/project/{project_id}/sql/new")
    print("\n2. Copy and paste the SQL below into the editor:")
    print("\n3. Click 'Run'")
    print("\n" + "-"*60)
    print(sql_statements)
    print("-"*60)
    print("\nAlternatively, to use psql, run:")
    print(f"  DATABASE_URL={url}/postgres")
    print("  psql $DATABASE_URL -f schema.sql")
    print("\n" + "="*60)

if __name__ == "__main__":
    init_database()

