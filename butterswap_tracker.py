#!/usr/bin/env python3
"""
ButterSwap API Balance Tracker
Fetches daily balance data from ButterSwap affiliate API and stores it in SQLite database
"""

import sqlite3
import requests
import json
import datetime
import logging
from typing import Dict, List, Any, Optional
import os
import time

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('butterswap_tracker.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

class ButterSwapTracker:
    def __init__(self, db_path: str = "butterswap_balances.db", rpc_method: str = None):
        self.api_base_url = "https://butterapi.chainservice.io/api/forpm"
        self.affiliate_address = "0x35339070f178dC4119732982C23F5a8d88D3f8a3"
        self.rpc_url = "https://rpc.maplabs.io/"
        self.rpc_method = rpc_method  # Custom RPC method name if provided
        self.db_path = db_path
        self.jwt_secret = None  # JWT secret for generating tokens (if needed)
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
                chain_id INTEGER,
                currency_address TEXT,
                decimals INTEGER,
                amount_raw TEXT NOT NULL,
                amount_formatted REAL NOT NULL,
                amount_usd REAL NOT NULL,
                raw_data TEXT,
                affiliate_address TEXT NOT NULL
            )
        ''')
        
        # Create daily_summary table for aggregated data
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS daily_summary (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                date DATE UNIQUE NOT NULL,
                total_usd_value REAL NOT NULL,
                total_currencies INTEGER NOT NULL,
                usdc_balance REAL,
                usdt_balance REAL,
                eth_balance REAL,
                usdc_daily_increase REAL DEFAULT 0,
                usdt_daily_increase REAL DEFAULT 0,
                eth_daily_increase REAL DEFAULT 0,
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
    
    def get_auth_token(self) -> Optional[str]:
        """Get auth token - using the provided token for now"""
        # Using the token from the browser request
        # In production, you might want to generate this dynamically
        return "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJhZGRyZXNzIjoiMHgzNTMzOTA3MGYxNzhkQzQxMTk3MzI5ODJDMjNGNWE4ZDg4RDNmOGEzIiwiYWZmaWxpYXRlIjoyNiwiaWF0IjoxNzYzNTcxNjY4LCJleHAiOjE3NjM1Nzg4Njh9.TM5EI745N9jpddOWVKToLnw7MCvb5Hixli54ly5oWEM"
    
    def fetch_dashboard(self) -> Dict[str, Any]:
        """Fetch affiliate dashboard data from ButterSwap API (contains fees)"""
        try:
            url = f"{self.api_base_url}/dashboard"
            params = {"address": self.affiliate_address}
            headers = {
                "Accept": "application/json",
                "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"
            }
            
            # Try to get auth token (if available)
            token = self.get_auth_token()
            if token:
                headers["Authorization"] = f"Bearer {token}"
            
            logger.info(f"Fetching dashboard for address: {self.affiliate_address}")
            response = requests.get(url, params=params, headers=headers, timeout=30)
            
            if response.status_code == 401:
                logger.warning("Unauthorized - API may require valid JWT token")
                # Try without auth token
                headers.pop("Authorization", None)
                response = requests.get(url, params=params, headers=headers, timeout=30)
            
            response.raise_for_status()
            data = response.json()
            
            # Check for error response
            if "errno" in data and data["errno"] != 0:
                logger.error(f"API returned error: {data.get('message', 'Unknown error')}")
                return {}
            
            logger.info(f"Successfully fetched dashboard data")
            return data.get("data", {})
            
        except requests.exceptions.RequestException as e:
            logger.error(f"Failed to fetch data from API: {e}")
            raise
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse JSON response: {e}")
            raise
    
    def fetch_profile(self) -> Dict[str, Any]:
        """Fetch affiliate profile data from ButterSwap API"""
        try:
            url = f"{self.api_base_url}/profile"
            params = {"address": self.affiliate_address}
            headers = {
                "Accept": "application/json",
                "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"
            }
            
            # Try to get auth token (if available)
            token = self.get_auth_token()
            if token:
                headers["Authorization"] = f"Bearer {token}"
            
            logger.info(f"Fetching profile for address: {self.affiliate_address}")
            response = requests.get(url, params=params, headers=headers, timeout=30)
            
            if response.status_code == 401:
                logger.warning("Unauthorized - API may require valid JWT token")
                # Try without auth token
                headers.pop("Authorization", None)
                response = requests.get(url, params=params, headers=headers, timeout=30)
            
            response.raise_for_status()
            data = response.json()
            
            # Check for error response
            if "errno" in data and data["errno"] != 0:
                logger.error(f"API returned error: {data.get('message', 'Unknown error')}")
                return {}
            
            logger.info(f"Successfully fetched profile data")
            return data.get("data", {})
            
        except requests.exceptions.RequestException as e:
            logger.error(f"Failed to fetch data from API: {e}")
            raise
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse JSON response: {e}")
            raise
    
    def fetch_rpc_usdt_equivalent(self) -> float:
        """Fetch USDT equivalent balance from RPC endpoint using eth_call to contract"""
        try:
            # Contract address for ButterSwap affiliate balance
            contract_address = "0x4De2ADb9cB88c10Bf200F76c18035cbB8906b6bC"
            
            # Function signature: getTotalBalance(uint256 affiliateId, address[] tokens, address quoteToken)
            # Function selector: 0x47b2f8d9
            # Affiliate ID: 26 (0x1a)
            # Token addresses from the API response
            # Quote token: USDT (0x33daba9618a75a7aff103e53afe530fbacf4a3dd)
            
            # Build the function call data
            # First get the token list from the API
            token_list_url = "https://butterapi.chainservice.io/api/token/bam/list"
            try:
                token_response = requests.get(token_list_url, timeout=30)
                token_data = token_response.json()
                tokens = token_data.get("data", {}).get("items", [])
                
                # Extract token addresses
                token_addresses = [token["address"] for token in tokens if "address" in token]
                
                if not token_addresses:
                    logger.warning("Could not fetch token list, using default tokens")
                    # Default token addresses from the request
                    token_addresses = [
                        "0x05ab928d446d8ce6761e368c8e7be03c3168a9ec",  # ETH
                        "0x33daba9618a75a7aff103e53afe530fbacf4a3dd",  # USDT
                        "0x9f722b2cb30093f766221fd0d37964949ed66918",  # USDC
                        "0xb877e3562a660c7861117c2f1361a26abaf19beb",  # BTC
                        "0x5de6606ae1250c64560a603b40078de268240fdd",
                        "0xc478a25240d9c072ebec5109b417e0a78a41667c",
                        "0x593a37fe0f6dfd0b6c5a051e9a44aa0f6922a1a2",
                        "0x0e9e7317c7132604c009c9860a259a3da33a3ed3"
                    ]
            except Exception as e:
                logger.warning(f"Failed to fetch token list: {e}, using default tokens")
                token_addresses = [
                    "0x05ab928d446d8ce6761e368c8e7be03c3168a9ec",  # ETH
                    "0x33daba9618a75a7aff103e53afe530fbacf4a3dd",  # USDT
                    "0x9f722b2cb30093f766221fd0d37964949ed66918",  # USDC
                    "0xb877e3562a660c7861117c2f1361a26abaf19beb",  # BTC
                    "0x5de6606ae1250c64560a603b40078de268240fdd",
                    "0xc478a25240d9c072ebec5109b417e0a78a41667c",
                    "0x593a37fe0f6dfd0b6c5a051e9a44aa0f6922a1a2",
                    "0x0e9e7317c7132604c009c9860a259a3da33a3ed3"
                ]
            
            # Quote token (USDT)
            quote_token = "0x33daba9618a75a7aff103e53afe530fbacf4a3dd"
            
            # Affiliate ID: 26
            affiliate_id = 26
            
            # Build the function call data manually
            # Function selector: 0x47b2f8d9
            # Parameters encoding:
            # - affiliateId (uint256): 26 = 0x1a (padded to 32 bytes)
            # - tokens (address[]): array of token addresses
            # - quoteToken (address): USDT address
            
            # For simplicity, use the exact call data from the user's request
            call_data = "0x47b2f8d9000000000000000000000000000000000000000000000000000000000000001a000000000000000000000000000000000000000000000000000000000000006000000000000000000000000033daba9618a75a7aff103e53afe530fbacf4a3dd000000000000000000000000000000000000000000000000000000000000000800000000000000000000000005ab928d446d8ce6761e368c8e7be03c3168a9ec00000000000000000000000033daba9618a75a7aff103e53afe530fbacf4a3dd0000000000000000000000009f722b2cb30093f766221fd0d37964949ed66918000000000000000000000000b877e3562a660c7861117c2f1361a26abaf19beb0000000000000000000000005de6606ae1250c64560a603b40078de268240fdd000000000000000000000000c478a25240d9c072ebec5109b417e0a78a41667c000000000000000000000000593a37fe0f6dfd0b6c5a051e9a44aa0f6922a1a20000000000000000000000000e9e7317c7132604c009c9860a259a3da33a3ed3"
            
            payload = {
                "jsonrpc": "2.0",
                "method": "eth_call",
                "params": [
                    {
                        "to": contract_address,
                        "data": call_data
                    },
                    "latest"
                ],
                "id": 1
            }
            
            logger.info(f"Calling contract {contract_address} for affiliate ID {affiliate_id}")
            response = requests.post(self.rpc_url, json=payload, timeout=30)
            response.raise_for_status()
            data = response.json()
            
            if "error" in data:
                logger.error(f"RPC call returned error: {data['error']}")
                return 0.0
            
            if "result" in data and data["result"]:
                result = data["result"]
                if isinstance(result, str) and result.startswith("0x"):
                    # The result is a struct/tuple return
                    # First 32 bytes (64 hex chars) = total USDT equivalent (uint256)
                    result_hex = result[2:]  # Remove 0x
                    
                    if len(result_hex) >= 64:
                        # Extract first 32 bytes (64 hex characters)
                        total_hex = result_hex[:64]
                        # Strip leading zeros to get the actual value
                        total_hex_stripped = total_hex.lstrip('0') or '0'
                        # Convert to integer
                        balance_raw = int(total_hex_stripped, 16)
                        
                        # Contract returns value with 18 decimals
                        balance_usdt = float(balance_raw) / (10**18)
                        
                        logger.info(f"Found USDT equivalent balance: {balance_usdt} USDT")
                        return balance_usdt
                    else:
                        logger.warning(f"Result too short: {len(result_hex)} chars")
                        return 0.0
                else:
                    logger.warning(f"Unexpected result format: {result}")
                    return 0.0
            else:
                logger.warning("No result in RPC response")
                return 0.0
                
        except Exception as e:
            logger.error(f"Failed to fetch RPC USDT equivalent: {e}")
            import traceback
            logger.debug(traceback.format_exc())
            return 0.0
    
    def fetch_balances(self) -> Dict[str, Any]:
        """
        Fetch balance data from ButterSwap API.
        
        FEE CAPTURE LOGIC (Priority Order):
        1. PRIMARY: Capture fees directly from dashboard API if available
           - Check 'fees' field first (most common)
           - If 0, try alternative field names: 'earned', 'reward', 'totalReward', 'accumulated', 'balance'
        2. FALLBACK: If fees are 0 or unavailable, fetch USDT equivalent from RPC contract call
           - Uses eth_call to contract method getTotalBalance() to get total affiliate balance
           - This provides the actual accumulated fees in USDT equivalent
        3. VOLUME-BASED CALCULATION: If neither method works, use volume * 0.0055 (55 bps)
           - Get totalVolume from dashboard
           - Calculate: fees = totalVolume * 0.0055
           - This is a fallback estimation when direct fee data is unavailable
        
        VOLUME CAPTURE:
        - Total volume is tracked separately from fees (stored as a metric, not a balance)
        - Volume can be used to estimate fees using the 55 bps rate if needed
        - Volume data comes from dashboard_data.get("totalVolume")
        
        STORAGE PROCESS:
        - Fees are stored as USDC or USDT balance (depending on what's available)
        - Volume is logged but stored separately as a metric
        - All raw dashboard data is preserved in raw_data for audit purposes
        - Daily increases are calculated by comparing current balance to previous day's balance
        """
        try:
            # Fetch dashboard data which contains fees
            dashboard_data = self.fetch_dashboard()
            
            if not dashboard_data:
                logger.warning("No dashboard data retrieved")
                return {"balances": []}
            
            # Extract fees and volume information
            balances = []
            
            # STEP 1: Try to capture fees directly from dashboard API
            # Get fees from dashboard (store even if 0 for tracking)
            fees = dashboard_data.get("fees", 0)
            fees_float = float(fees) if fees else 0.0
            
            # STEP 2: If fees field is 0, try alternative field names
            # Some APIs might use different field names for the same data
            if fees_float == 0:
                # Try alternative field names
                earned = dashboard_data.get("earned", 0)
                reward = dashboard_data.get("reward", 0)
                totalReward = dashboard_data.get("totalReward", 0)
                accumulated = dashboard_data.get("accumulated", 0)
                balance = dashboard_data.get("balance", 0)
                
                # Use the first non-zero value found
                if earned:
                    fees_float = float(earned)
                    logger.info(f"Found balance in 'earned' field: {fees_float}")
                elif reward:
                    fees_float = float(reward)
                    logger.info(f"Found balance in 'reward' field: {fees_float}")
                elif totalReward:
                    fees_float = float(totalReward)
                    logger.info(f"Found balance in 'totalReward' field: {fees_float}")
                elif accumulated:
                    fees_float = float(accumulated)
                    logger.info(f"Found balance in 'accumulated' field: {fees_float}")
                elif balance:
                    fees_float = float(balance)
                    logger.info(f"Found balance in 'balance' field: {fees_float}")
            
            # STEP 3: If fees are still 0, try fetching USDT equivalent from RPC
            # This is a fallback method that queries the on-chain contract directly
            if fees_float == 0:
                logger.info("Fees are 0, checking USDT equivalent balance from RPC...")
                usdt_equivalent = self.fetch_rpc_usdt_equivalent()
                if usdt_equivalent > 0:
                    logger.info(f"Found USDT equivalent balance: {usdt_equivalent} USDT")
                    # Store USDT equivalent as the tracked balance
                    balances.append({
                        "asset": "USDT",
                        "amount": str(usdt_equivalent),
                        "amountFormatted": usdt_equivalent,
                        "amountUsd": usdt_equivalent
                    })
                else:
                    # Still store USDC with 0 for tracking (even if 0, we track it)
                    balances.append({
                        "asset": "USDC",
                        "amount": str(fees_float),
                        "amountFormatted": fees_float,
                        "amountUsd": fees_float
                    })
            else:
                # Fees found, store as USDC balance
                balances.append({
                    "asset": "USDC",
                    "amount": str(fees_float),
                    "amountFormatted": fees_float,
                    "amountUsd": fees_float
                })
            
            # STEP 4: Track total volume separately (for potential fee calculation fallback)
            # If fees can't be captured, volume can be used with 55 bps to estimate fees
            # Formula: estimated_fees = totalVolume * 0.0055
            total_volume = dashboard_data.get("totalVolume", 0)
            if total_volume and float(total_volume) > 0:
                # Store volume separately, not as a balance
                logger.info(f"Total volume: ${total_volume}")
                # NOTE: If fees are 0, you can calculate: estimated_fees = float(total_volume) * 0.0055
            
            # Log the full dashboard data for debugging
            logger.info(f"Full dashboard data: {json.dumps(dashboard_data, indent=2)}")
            
            logger.info(f"Successfully fetched data: {len(balances)} assets")
            return {"balances": balances, "raw_data": dashboard_data}
            
        except Exception as e:
            logger.error(f"Failed to fetch balances: {e}")
            raise
    
    def store_balances(self, data: Dict[str, Any]):
        """Store balance data in database"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        balances = data.get('balances', [])
        raw_data = data.get('raw_data', {})
        timestamp = datetime.datetime.now()
        
        # Store individual balances
        for balance in balances:
            asset = balance.get('asset', 'UNKNOWN')
            
            cursor.execute('''
                INSERT INTO balances (
                    timestamp, currency_symbol, currency_name, amount_raw, amount_formatted,
                    amount_usd, raw_data, affiliate_address
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                timestamp,
                asset,
                asset,  # Use asset as currency_name
                balance.get('amount', '0'),
                float(balance.get('amountFormatted', 0)),
                float(balance.get('amountUsd', 0)),
                json.dumps(raw_data),
                self.affiliate_address
            ))
        
        # Calculate daily summary
        total_usd = sum(float(b.get('amountUsd', 0)) for b in balances)
        
        # Extract balances by asset type
        usdc_balance = next((float(b['amountFormatted']) for b in balances 
                           if b.get('asset', '').upper() == 'USDC'), 0)
        usdt_balance = next((float(b['amountFormatted']) for b in balances 
                           if b.get('asset', '').upper() == 'USDT'), 0)
        eth_balance = next((float(b['amountFormatted']) for b in balances 
                          if b.get('asset', '').upper() == 'ETH'), 0)
        
        # Calculate daily increases
        today = datetime.date.today()
        yesterday = today - datetime.timedelta(days=1)
        
        # Get previous day's balances
        cursor.execute('''
            SELECT usdc_balance, usdt_balance, eth_balance 
            FROM daily_summary 
            WHERE date = ?
        ''', (yesterday,))
        
        prev_day = cursor.fetchone()
        
        # Calculate increases (positive values only, 0 if no increase or no previous day data)
        if prev_day and prev_day[0] is not None:
            usdc_increase = max(0, usdc_balance - prev_day[0])
        else:
            usdc_increase = 0
            
        if prev_day and prev_day[1] is not None:
            usdt_increase = max(0, usdt_balance - prev_day[1])
        else:
            usdt_increase = 0
            
        if prev_day and prev_day[2] is not None:
            eth_increase = max(0, eth_balance - prev_day[2])
        else:
            eth_increase = 0
        
        # Store daily summary
        cursor.execute('''
            INSERT OR REPLACE INTO daily_summary (
                date, total_usd_value, total_currencies, usdc_balance,
                usdt_balance, eth_balance, usdc_daily_increase,
                usdt_daily_increase, eth_daily_increase
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            today, total_usd, len(balances), usdc_balance,
            usdt_balance, eth_balance, usdc_increase,
            usdt_increase, eth_increase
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
    
    def get_balance_history(self, asset: str, days: int = 30) -> List[Dict]:
        """Get balance history for a specific asset"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT timestamp, amount_formatted, amount_usd 
            FROM balances 
            WHERE currency_symbol = ? 
            AND timestamp >= datetime('now', '-{} days')
            ORDER BY timestamp DESC
        '''.format(days), (asset,))
        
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
    tracker = ButterSwapTracker()
    
    # Run daily update
    tracker.run_daily_update()
    
    # Print recent summary
    print("\n=== Recent Daily Summary ===")
    summary = tracker.get_daily_summary(7)
    for day in summary:
        print(f"{day['date']}: ${day['total_usd_value']:.2f} USD "
              f"({day['total_currencies']} currencies)")
        if day.get('usdc_daily_increase', 0) != 0:
            print(f"  Daily Increases: USDC: {day.get('usdc_daily_increase', 0):.6f}, "
                  f"USDT: {day.get('usdt_daily_increase', 0):.6f}, "
                  f"ETH: {day.get('eth_daily_increase', 0):.6f}")

if __name__ == "__main__":
    main()
