#!/usr/bin/env python3
"""
Relay.link API Balance Tracker
Fetches daily balance data and stores it in SQLite database
"""

import sqlite3
import requests
import json
import datetime
import logging
from typing import Dict, List, Any
import os

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('relay_tracker.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

class RelayTracker:
    def __init__(self, db_path: str = "relay_balances.db"):
        self.api_url = "https://api.relay.link/app-fees/0x9c9aA90363630d4ab1D9dbF416cc3BBC8d3Ed502/balances"
        self.db_path = db_path
        self.init_database()
    
    def init_database(self):
        """Initialize SQLite database with required tables"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Create balances table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS balances (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                currency_symbol TEXT NOT NULL,
                currency_name TEXT NOT NULL,
                chain_id INTEGER NOT NULL,
                currency_address TEXT NOT NULL,
                decimals INTEGER NOT NULL,
                amount_raw TEXT NOT NULL,
                amount_formatted REAL NOT NULL,
                amount_usd REAL NOT NULL,
                minimum_amount TEXT NOT NULL,
                logo_uri TEXT,
                verified BOOLEAN DEFAULT FALSE
            )
        ''')
        
        # Create daily_summary table for aggregated data
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS daily_summary (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                date DATE UNIQUE NOT NULL,
                total_usd_value REAL NOT NULL,
                total_currencies INTEGER NOT NULL,
                eth_balance REAL,
                usdc_balance REAL,
                usdt_balance REAL,
                wbtc_balance REAL,
                eth_daily_increase REAL DEFAULT 0,
                usdc_daily_increase REAL DEFAULT 0,
                usdt_daily_increase REAL DEFAULT 0,
                wbtc_daily_increase REAL DEFAULT 0,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # Create indexes for better performance
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_timestamp ON balances(timestamp)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_currency ON balances(currency_symbol)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_date ON daily_summary(date)')
        
        conn.commit()
        conn.close()
        logger.info("Database initialized successfully")
    
    def fetch_balances(self) -> Dict[str, Any]:
        """Fetch balance data from Relay.link API"""
        try:
            response = requests.get(self.api_url, timeout=30)
            response.raise_for_status()
            data = response.json()
            logger.info(f"Successfully fetched data: {len(data.get('balances', []))} currencies")
            return data
        except requests.exceptions.RequestException as e:
            logger.error(f"Failed to fetch data from API: {e}")
            raise
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse JSON response: {e}")
            raise
    
    def store_balances(self, data: Dict[str, Any]):
        """Store balance data in database"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        balances = data.get('balances', [])
        timestamp = datetime.datetime.now()
        
        # Store individual balances
        for balance in balances:
            currency = balance['currency']
            metadata = currency.get('metadata', {})
            
            cursor.execute('''
                INSERT INTO balances (
                    timestamp, currency_symbol, currency_name, chain_id,
                    currency_address, decimals, amount_raw, amount_formatted,
                    amount_usd, minimum_amount, logo_uri, verified
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                timestamp,
                currency['symbol'],
                currency['name'],
                currency['chainId'],
                currency['address'],
                currency['decimals'],
                balance['amount'],
                float(balance['amountFormatted']),
                float(balance['amountUsd']),
                balance['minimumAmount'],
                metadata.get('logoURI'),
                metadata.get('verified', False)
            ))
        
        # Calculate daily summary
        total_usd = sum(float(b['amountUsd']) for b in balances)
        eth_balance = next((float(b['amountFormatted']) for b in balances 
                          if b['currency']['symbol'] == 'ETH'), 0)
        usdc_balance = next((float(b['amountFormatted']) for b in balances 
                           if b['currency']['symbol'] == 'USDC'), 0)
        usdt_balance = next((float(b['amountFormatted']) for b in balances 
                           if b['currency']['symbol'] == 'USDT'), 0)
        wbtc_balance = next((float(b['amountFormatted']) for b in balances 
                           if b['currency']['symbol'] == 'WBTC'), 0)
        
        # Calculate daily increases
        today = datetime.date.today()
        yesterday = today - datetime.timedelta(days=1)
        
        # Get previous day's balances
        cursor.execute('''
            SELECT eth_balance, usdc_balance, usdt_balance, wbtc_balance 
            FROM daily_summary 
            WHERE date = ?
        ''', (yesterday,))
        
        prev_day = cursor.fetchone()
        
        # Calculate increases (positive values only, 0 if no increase or no previous day data)
        if prev_day and prev_day[0] is not None:
            eth_increase = max(0, eth_balance - prev_day[0])
        else:
            eth_increase = 0
            
        if prev_day and prev_day[1] is not None:
            usdc_increase = max(0, usdc_balance - prev_day[1])
        else:
            usdc_increase = 0
            
        if prev_day and prev_day[2] is not None:
            usdt_increase = max(0, usdt_balance - prev_day[2])
        else:
            usdt_increase = 0
            
        if prev_day and prev_day[3] is not None:
            wbtc_increase = max(0, wbtc_balance - prev_day[3])
        else:
            wbtc_increase = 0
        
        # Store daily summary
        cursor.execute('''
            INSERT OR REPLACE INTO daily_summary (
                date, total_usd_value, total_currencies, eth_balance,
                usdc_balance, usdt_balance, wbtc_balance,
                eth_daily_increase, usdc_daily_increase, usdt_daily_increase, wbtc_daily_increase
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            today, total_usd, len(balances), eth_balance,
            usdc_balance, usdt_balance, wbtc_balance,
            eth_increase, usdc_increase, usdt_increase, wbtc_increase
        ))
        
        conn.commit()
        conn.close()
        logger.info(f"Stored {len(balances)} balances and daily summary")
    
    def get_daily_summary(self, days: int = 30) -> List[Dict]:
        """Get daily summary for the last N days"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT * FROM daily_summary 
            ORDER BY date DESC 
            LIMIT ?
        ''', (days,))
        
        columns = [description[0] for description in cursor.description]
        results = [dict(zip(columns, row)) for row in cursor.fetchall()]
        
        conn.close()
        return results
    
    def get_balance_history(self, currency_symbol: str, days: int = 30) -> List[Dict]:
        """Get balance history for a specific currency"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT timestamp, amount_formatted, amount_usd 
            FROM balances 
            WHERE currency_symbol = ? 
            AND timestamp >= datetime('now', '-{} days')
            ORDER BY timestamp DESC
        '''.format(days), (currency_symbol,))
        
        columns = [description[0] for description in cursor.description]
        results = [dict(zip(columns, row)) for row in cursor.fetchall()]
        
        conn.close()
        return results
    
    def run_daily_update(self):
        """Main method to run daily update"""
        try:
            logger.info("Starting daily balance update")
            data = self.fetch_balances()
            self.store_balances(data)
            logger.info("Daily update completed successfully")
        except Exception as e:
            logger.error(f"Daily update failed: {e}")
            raise

def main():
    """Main function for command line usage"""
    tracker = RelayTracker()
    
    # Run daily update
    tracker.run_daily_update()
    
    # Print recent summary
    print("\n=== Recent Daily Summary ===")
    summary = tracker.get_daily_summary(7)
    for day in summary:
        print(f"{day['date']}: ${day['total_usd_value']:.2f} USD "
              f"({day['total_currencies']} currencies)")
        if day.get('usdc_daily_increase', 0) != 0:
            print(f"  Daily Increases: ETH: {day.get('eth_daily_increase', 0):.6f}, "
                  f"USDC: {day.get('usdc_daily_increase', 0):.6f}, "
                  f"USDT: {day.get('usdt_daily_increase', 0):.6f}, "
                  f"WBTC: {day.get('wbtc_daily_increase', 0):.6f}")

if __name__ == "__main__":
    main()
