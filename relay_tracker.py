#!/usr/bin/env python3
"""
Relay.link API Balance Tracker

Fetches daily balance data from Relay.link API and stores it in SQLite database.

This module provides functionality to:
- Fetch balance data from the Relay.link API
- Store balance data in a SQLite database
- Track daily summaries and increases
- Query historical balance data

Dependencies:
    - sqlite3: Database operations
    - requests: HTTP API calls
    - datetime: Date/time handling
    - logging: Logging functionality

Configuration:
    Environment variables can be used to configure:
    - RELAY_API_URL: API endpoint URL
    - RELAY_DB_PATH: Database file path (default: relay_balances.db)
    - RELAY_LOG_FILE: Log file path (default: relay_tracker.log)
    - RELAY_TIMEOUT: Request timeout in seconds (default: 30)
    - RELAY_LOG_LEVEL: Logging level (default: INFO)

Example Usage:
    >>> from relay_tracker import RelayTracker
    >>> tracker = RelayTracker()
    >>> tracker.run_daily_update()
    >>> summary = tracker.get_daily_summary(days=7)
    >>> print(summary)
"""

import sqlite3
import requests
import json
import datetime
import logging
from typing import Dict, List, Any, Optional
import os
from dataclasses import dataclass

# Constants
DEFAULT_TIMEOUT = 30
DEFAULT_SUMMARY_DAYS = 7
DEFAULT_HISTORY_DAYS = 30
DEFAULT_API_URL = "https://api.relay.link/app-fees/0x9c9aA90363630d4ab1D9dbF416cc3BBC8d3Ed502/balances"
DEFAULT_DB_PATH = "relay_balances.db"
DEFAULT_LOG_FILE = "relay_tracker.log"

# Configure logging
log_level = os.getenv('RELAY_LOG_LEVEL', 'INFO').upper()
logging.basicConfig(
    level=getattr(logging, log_level, logging.INFO),
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(os.getenv('RELAY_LOG_FILE', DEFAULT_LOG_FILE)),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


@dataclass
class Config:
    """Configuration class for RelayTracker"""
    api_url: str = os.getenv('RELAY_API_URL', DEFAULT_API_URL)
    db_path: str = os.getenv('RELAY_DB_PATH', DEFAULT_DB_PATH)
    log_file: str = os.getenv('RELAY_LOG_FILE', DEFAULT_LOG_FILE)
    timeout: int = int(os.getenv('RELAY_TIMEOUT', str(DEFAULT_TIMEOUT)))
    log_level: str = os.getenv('RELAY_LOG_LEVEL', 'INFO')


class RelayTracker:
    """
    Relay.link API Balance Tracker
    
    Fetches balance data from Relay.link API and stores it in SQLite database.
    Tracks daily summaries and calculates daily increases for major currencies.
    
    Attributes:
        api_url (str): API endpoint URL
        db_path (str): Path to SQLite database file
        timeout (int): Request timeout in seconds
    """
    
    def __init__(self, db_path: Optional[str] = None, api_url: Optional[str] = None, 
                 timeout: Optional[int] = None, config: Optional[Config] = None):
        """
        Initialize RelayTracker.
        
        Args:
            db_path: Path to SQLite database file. If None, uses default or config.
            api_url: API endpoint URL. If None, uses default or config.
            timeout: Request timeout in seconds. If None, uses default or config.
            config: Configuration object. If provided, overrides individual parameters.
        """
        if config:
            self.api_url = config.api_url
            self.db_path = config.db_path
            self.timeout = config.timeout
        else:
            self.api_url = api_url or os.getenv('RELAY_API_URL', DEFAULT_API_URL)
            self.db_path = db_path or os.getenv('RELAY_DB_PATH', DEFAULT_DB_PATH)
            self.timeout = timeout or int(os.getenv('RELAY_TIMEOUT', str(DEFAULT_TIMEOUT)))
        
        self.init_database()
    
    def init_database(self) -> None:
        """
        Initialize SQLite database with required tables and indexes.
        
        Creates:
        - balances table: Stores individual currency balances
        - daily_summary table: Stores aggregated daily summaries
        - Indexes: For performance optimization
        
        Raises:
            sqlite3.Error: If database initialization fails
        """
        conn = sqlite3.connect(self.db_path)
        try:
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
            logger.info("Database initialized successfully")
        except sqlite3.Error as e:
            conn.rollback()
            logger.error(f"Database initialization failed: {e}")
            raise
        finally:
            conn.close()
    
    def _validate_balance(self, balance: Dict[str, Any]) -> bool:
        """
        Validate that a balance entry has all required fields.
        
        Args:
            balance: Balance dictionary to validate
            
        Returns:
            True if valid, False otherwise
        """
        required_fields = ['currency', 'amount', 'amountFormatted', 'amountUsd', 'minimumAmount']
        if not all(field in balance for field in required_fields):
            return False
        
        currency = balance.get('currency', {})
        currency_required = ['symbol', 'name', 'chainId', 'address', 'decimals']
        return all(field in currency for field in currency_required)
    
    def fetch_balances(self) -> Dict[str, Any]:
        """
        Fetch balance data from Relay.link API.
        
        Makes an HTTP GET request to the API endpoint and returns the response data.
        
        Returns:
            Dictionary containing 'balances' list with currency data. Each balance
            includes currency info, amounts (raw, formatted, USD), and metadata.
            
        Raises:
            requests.exceptions.RequestException: If API request fails
            json.JSONDecodeError: If response is not valid JSON
            
        Example:
            >>> tracker = RelayTracker()
            >>> data = tracker.fetch_balances()
            >>> print(len(data['balances']))
            10
        """
        max_retries = 3
        retry_delay = 2
        
        for attempt in range(max_retries):
            try:
                response = requests.get(self.api_url, timeout=self.timeout)
                response.raise_for_status()
                data = response.json()
                
                balances = data.get('balances', [])
                logger.info(f"Successfully fetched data: {len(balances)} currencies")
                return data
                
            except requests.exceptions.Timeout as e:
                logger.warning(f"Request timeout (attempt {attempt + 1}/{max_retries}): {e}")
                if attempt < max_retries - 1:
                    import time
                    time.sleep(retry_delay * (attempt + 1))
                    continue
                raise
                
            except requests.exceptions.RequestException as e:
                logger.error(f"Failed to fetch data from API: {e}")
                if attempt < max_retries - 1:
                    import time
                    time.sleep(retry_delay * (attempt + 1))
                    continue
                raise
                
            except json.JSONDecodeError as e:
                logger.error(f"Failed to parse JSON response: {e}")
                raise
        
        # Should not reach here, but just in case
        raise Exception("Failed to fetch balances after retries")
    
    def _calculate_balance_map(self, balances: List[Dict[str, Any]]) -> Dict[str, float]:
        """
        Calculate balance map for efficient currency lookup.
        
        Args:
            balances: List of balance dictionaries
            
        Returns:
            Dictionary mapping currency symbols to formatted amounts
        """
        balance_map = {}
        for balance in balances:
            currency = balance.get('currency', {})
            symbol = currency.get('symbol', '').upper()
            if symbol:
                try:
                    balance_map[symbol] = float(balance.get('amountFormatted', 0))
                except (ValueError, TypeError):
                    logger.warning(f"Invalid amountFormatted for {symbol}: {balance.get('amountFormatted')}")
                    balance_map[symbol] = 0.0
        return balance_map
    
    def _calculate_daily_increases(self, cursor: sqlite3.Cursor, balance_map: Dict[str, float], 
                                   yesterday: datetime.date) -> Dict[str, float]:
        """
        Calculate daily increases for tracked currencies.
        
        Only positive increases are tracked (decreases are set to 0).
        If no previous day data exists, all increases are set to 0.
        
        Args:
            cursor: Database cursor
            balance_map: Dictionary mapping currency symbols to current balances
            yesterday: Date of previous day
            
        Returns:
            Dictionary mapping currency names to daily increases
        """
        # Get previous day's balances
        cursor.execute('''
            SELECT eth_balance, usdc_balance, usdt_balance, wbtc_balance 
            FROM daily_summary 
            WHERE date = ?
        ''', (yesterday,))
        
        prev_day = cursor.fetchone()
        
        # Currency mapping: (symbol, index in prev_day tuple, key in result dict)
        currencies = [
            ('ETH', 0, 'eth_increase'),
            ('USDC', 1, 'usdc_increase'),
            ('USDT', 2, 'usdt_increase'),
            ('WBTC', 3, 'wbtc_increase')
        ]
        
        increases = {}
        for symbol, idx, key in currencies:
            current_balance = balance_map.get(symbol, 0.0)
            
            if prev_day and prev_day[idx] is not None:
                # Only track positive increases, not decreases
                increases[key] = max(0, current_balance - prev_day[idx])
            else:
                # No previous day data, so no increase to track
                increases[key] = 0.0
        
        return increases
    
    def store_balances(self, data: Dict[str, Any]) -> None:
        """
        Store balance data in database.
        
        Validates input data, stores individual balances, calculates daily summary,
        and tracks daily increases for major currencies.
        
        Args:
            data: Dictionary containing 'balances' list with currency data.
                  Each balance should have currency info, amounts, and metadata.
                  
        Raises:
            ValueError: If data is invalid or missing required fields.
            sqlite3.Error: If database operation fails.
            
        Example:
            >>> data = {"balances": [...]}
            >>> tracker.store_balances(data)
        """
        if not data:
            raise ValueError("Invalid data: data dictionary is empty")
        
        if 'balances' not in data:
            raise ValueError("Invalid data: missing 'balances' key")
        
        balances = data.get('balances', [])
        if not balances:
            logger.warning("No balances to store")
            # Still create daily summary with 0 values for tracking
            balances = []
        
        conn = sqlite3.connect(self.db_path)
        try:
            cursor = conn.cursor()
            timestamp = datetime.datetime.now()
            
            # Store individual balances with validation
            stored_count = 0
            for balance in balances:
                if not self._validate_balance(balance):
                    logger.warning(f"Skipping invalid balance entry: {balance.get('currency', {}).get('symbol', 'UNKNOWN')}")
                    continue
                
                currency = balance['currency']
                metadata = currency.get('metadata', {})
                
                try:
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
                    stored_count += 1
                except (KeyError, ValueError, TypeError) as e:
                    logger.error(f"Error storing balance for {currency.get('symbol', 'UNKNOWN')}: {e}")
                    continue
            
            # Calculate daily summary efficiently using balance map
            balance_map = self._calculate_balance_map(balances)
            total_usd = sum(float(b.get('amountUsd', 0)) for b in balances if self._validate_balance(b))
            
            eth_balance = balance_map.get('ETH', 0.0)
            usdc_balance = balance_map.get('USDC', 0.0)
            usdt_balance = balance_map.get('USDT', 0.0)
            wbtc_balance = balance_map.get('WBTC', 0.0)
            
            # Calculate daily increases
            today = datetime.date.today()
            yesterday = today - datetime.timedelta(days=1)
            
            increases = self._calculate_daily_increases(cursor, balance_map, yesterday)
            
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
                increases['eth_increase'], increases['usdc_increase'], 
                increases['usdt_increase'], increases['wbtc_increase']
            ))
            
            conn.commit()
            logger.info(f"Stored {stored_count} balances and daily summary")
            
        except sqlite3.Error as e:
            conn.rollback()
            logger.error(f"Database error: {e}")
            raise
        except Exception as e:
            conn.rollback()
            logger.error(f"Unexpected error storing balances: {e}")
            raise
        finally:
            conn.close()
    
    def get_daily_summary(self, days: int = DEFAULT_HISTORY_DAYS) -> List[Dict[str, Any]]:
        """
        Get daily summary for the last N days.
        
        Args:
            days: Number of days of history to retrieve (default: 30).
                  Must be non-negative.
                  
        Returns:
            List of dictionaries containing daily summary data.
            Each dictionary includes date, total_usd_value, currency balances,
            and daily increases.
            
        Raises:
            ValueError: If days is negative.
            sqlite3.Error: If database query fails.
            
        Example:
            >>> summary = tracker.get_daily_summary(days=7)
            >>> print(summary[0]['total_usd_value'])
            27954.02
        """
        if days < 0:
            raise ValueError("days must be non-negative")
        
        conn = sqlite3.connect(self.db_path)
        try:
            cursor = conn.cursor()
            
            cursor.execute('''
                SELECT * FROM daily_summary 
                ORDER BY date DESC 
                LIMIT ?
            ''', (days,))
            
            columns = [description[0] for description in cursor.description]
            results = [dict(zip(columns, row)) for row in cursor.fetchall()]
            
            return results
        except sqlite3.Error as e:
            logger.error(f"Database error retrieving daily summary: {e}")
            raise
        finally:
            conn.close()
    
    def get_balance_history(self, currency_symbol: str, days: int = DEFAULT_HISTORY_DAYS) -> List[Dict[str, Any]]:
        """
        Get balance history for a specific currency.
        
        Args:
            currency_symbol: Symbol of the currency (e.g., 'ETH', 'USDC').
                           Cannot be empty.
            days: Number of days of history to retrieve (default: 30).
                  Must be non-negative.
                  
        Returns:
            List of dictionaries containing timestamp, amount_formatted, and amount_usd.
            
        Raises:
            ValueError: If currency_symbol is empty or days is negative.
            sqlite3.Error: If database query fails.
            
        Example:
            >>> history = tracker.get_balance_history('ETH', days=30)
            >>> print(history[0]['amount_formatted'])
            3.23
        """
        if not currency_symbol:
            raise ValueError("currency_symbol cannot be empty")
        
        if days < 0:
            raise ValueError("days must be non-negative")
        
        conn = sqlite3.connect(self.db_path)
        try:
            cursor = conn.cursor()
            
            # Fixed SQL injection vulnerability: use parameterized query for days
            cursor.execute('''
                SELECT timestamp, amount_formatted, amount_usd 
                FROM balances 
                WHERE currency_symbol = ? 
                AND timestamp >= datetime('now', '-' || ? || ' days')
                ORDER BY timestamp DESC
            ''', (currency_symbol, days))
            
            columns = [description[0] for description in cursor.description]
            results = [dict(zip(columns, row)) for row in cursor.fetchall()]
            
            return results
        except sqlite3.Error as e:
            logger.error(f"Database error retrieving balance history: {e}")
            raise
        finally:
            conn.close()
    
    def run_daily_update(self) -> None:
        """
        Main method to run daily update.
        
        Fetches balance data from API and stores it in the database.
        This is the primary method to call for automated daily updates.
        
        Raises:
            Exception: If fetch or store operations fail.
            
        Example:
            >>> tracker = RelayTracker()
            >>> tracker.run_daily_update()
        """
        try:
            logger.info("Starting daily balance update")
            data = self.fetch_balances()
            self.store_balances(data)
            logger.info("Daily update completed successfully")
        except Exception as e:
            logger.error(f"Daily update failed: {e}")
            raise


def main():
    """
    Main function for command line usage.
    
    Creates a RelayTracker instance, runs daily update, and prints recent summary.
    """
    tracker = RelayTracker()
    
    try:
        # Run daily update
        tracker.run_daily_update()
        
        # Print recent summary
        print("\n=== Recent Daily Summary ===")
        summary = tracker.get_daily_summary(DEFAULT_SUMMARY_DAYS)
        for day in summary:
            print(f"{day['date']}: ${day['total_usd_value']:.2f} USD "
                  f"({day['total_currencies']} currencies)")
            if day.get('usdc_daily_increase', 0) != 0:
                print(f"  Daily Increases: ETH: {day.get('eth_daily_increase', 0):.6f}, "
                      f"USDC: {day.get('usdc_daily_increase', 0):.6f}, "
                      f"USDT: {day.get('usdt_daily_increase', 0):.6f}, "
                      f"WBTC: {day.get('wbtc_daily_increase', 0):.6f}")
    except Exception as e:
        logger.error(f"Error in main: {e}")
        raise


if __name__ == "__main__":
    main()
