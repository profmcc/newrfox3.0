#!/usr/bin/env python3
"""
Chainflip GraphQL API Balance Tracker
Fetches daily balance data from Chainflip reporting service and stores it in SQLite database
"""

import sqlite3
import requests
import json
import datetime
import logging
from typing import Dict, List, Any, Optional
import os

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('chainflip_tracker.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

class ChainflipTracker:
    def __init__(self, db_path: str = "chainflip_balances.db"):
        self.graphql_url = "https://reporting-service.chainflip.io/graphql"
        self.broker_address = "cFMeDPtPHccVYdBSJKTtCYuy7rewFNpro3xZBKaCGbSS2xhRi"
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
                asset TEXT NOT NULL,
                chain TEXT,
                amount_raw TEXT,
                amount_formatted REAL,
                amount_usd REAL,
                broker_address TEXT NOT NULL,
                raw_data TEXT
            )
        ''')
        
        # Create daily_summary table for aggregated data
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS daily_summary (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                date DATE UNIQUE NOT NULL,
                total_usd_value REAL NOT NULL,
                total_assets INTEGER NOT NULL,
                flip_balance REAL,
                usdc_balance REAL,
                usdt_balance REAL,
                eth_balance REAL,
                btc_balance REAL,
                flip_daily_increase REAL DEFAULT 0,
                usdc_daily_increase REAL DEFAULT 0,
                usdt_daily_increase REAL DEFAULT 0,
                eth_daily_increase REAL DEFAULT 0,
                btc_daily_increase REAL DEFAULT 0,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # Create indexes for better performance
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_timestamp ON balances(timestamp)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_asset ON balances(asset)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_date ON daily_summary(date)')
        
        conn.commit()
        conn.close()
        logger.info("Database initialized successfully")
    
    def query_graphql(self, query: str, variables: Optional[Dict] = None) -> Dict[str, Any]:
        """Execute a GraphQL query"""
        try:
            payload = {
                "query": query,
            }
            if variables:
                payload["variables"] = variables
            
            response = requests.post(
                self.graphql_url,
                json=payload,
                headers={
                    "Content-Type": "application/json",
                    "Accept": "application/json"
                },
                timeout=30
            )
            response.raise_for_status()
            data = response.json()
            
            if "errors" in data:
                logger.error(f"GraphQL errors: {data['errors']}")
                raise Exception(f"GraphQL errors: {data['errors']}")
            
            return data
        except requests.exceptions.RequestException as e:
            logger.error(f"Failed to fetch data from GraphQL API: {e}")
            raise
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse JSON response: {e}")
            raise
    
    def get_broker_account(self) -> Optional[Dict]:
        """Get broker account information using GraphQL"""
        try:
            # Query for account by SS58 address with broker account details
            # Using cache-service.chainflip.io which has the brokerAccountByIdSs58 field
            query = """
            query GetBrokerAccount($idSs58: String!) {
                accountByIdSs58(idSs58: $idSs58) {
                    idSs58
                    brokerAccountByIdSs58 {
                        idSs58
                        flipBalance
                        earnedFeesUsdc
                        bondedFlipBalance
                        withdrawalAddress
                        alias
                    }
                }
            }
            """
            
            variables = {
                "idSs58": self.broker_address
            }
            
            # Use cache-service instead of reporting-service for broker account data
            original_url = self.graphql_url
            self.graphql_url = "https://cache-service.chainflip.io/graphql"
            
            try:
                data = self.query_graphql(query, variables)
                account = data.get("data", {}).get("accountByIdSs58")
                
                if account and account.get("brokerAccountByIdSs58"):
                    broker_account = account.get("brokerAccountByIdSs58")
                    logger.info(f"Successfully fetched broker account data for: {self.broker_address}")
                    logger.info(f"Earned fees (USDC): {broker_account.get('earnedFeesUsdc')}")
                    return broker_account
                else:
                    logger.warning(f"Broker account not found for: {self.broker_address}")
                    return None
            finally:
                self.graphql_url = original_url
                
        except Exception as e:
            logger.error(f"Error fetching broker account: {e}")
            return None
    
    def get_swap_requests(self, limit: int = 100) -> List[Dict]:
        """Get recent swap requests - Note: broker filtering not available in GraphQL schema"""
        try:
            # Query for recent swap requests
            # Note: The GraphQL schema doesn't expose broker filtering directly
            # We'll track general metrics for now
            query = """
            query GetSwapRequests($first: Int) {
                allSwapRequests(first: $first, orderBy: ID_DESC) {
                    nodes {
                        id
                        swapRequestNativeId
                        sourceAsset
                        destAsset
                        inputAmount
                        outputAmount
                        ingressAmount
                        egressAmount
                        ingressValueUsd
                        egressValueUsd
                    }
                }
            }
            """
            
            variables = {
                "first": limit
            }
            
            data = self.query_graphql(query, variables)
            swaps = data.get("data", {}).get("allSwapRequests", {}).get("nodes", [])
            
            logger.info(f"Found {len(swaps)} swap requests (broker filtering not available in schema)")
            return swaps
            
        except Exception as e:
            logger.error(f"Error fetching swap requests: {e}")
            return []
    
    def get_accumulated_fees(self) -> Dict[str, Any]:
        """
        Get accumulated fees/balances for the broker.
        
        FEE CAPTURE LOGIC:
        - PRIMARY: Capture fees directly from GraphQL API via brokerAccountByIdSs58 query
        - Field: earnedFeesUsdc (stored in micro-units with 6 decimals)
        - Conversion: Divide by 1,000,000 to get USDC amount (e.g., 1000000 micro-USDC = 1 USDC)
        - This is the direct fee capture method - no fallback needed as fees are always available
        
        VOLUME-BASED FALLBACK (if needed):
        - If fees are unavailable, could use volume * 0.0055 (55 bps) as estimation
        - However, Chainflip provides earnedFeesUsdc directly, so this fallback is typically not needed
        
        STORAGE:
        - Fees are stored as USDC balance
        - FLIP token balance is also tracked separately (native Chainflip token)
        - Daily increases calculated by comparing current balance to previous day
        """
        try:
            # Get broker account info which contains earnedFeesUsdc
            # This is the primary fee capture method - direct from GraphQL API
            broker_account = self.get_broker_account()
            
            if not broker_account:
                logger.warning("Broker account not found")
                return {
                    "broker_address": self.broker_address,
                    "timestamp": datetime.datetime.now().isoformat(),
                    "fees_by_asset": {},
                    "total_fees": 0
                }
            
            # Extract earned fees (in micro-units, 6 decimals)
            # Chainflip stores fees in micro-units (1 USDC = 1,000,000 micro-USDC)
            # We need to divide by 1,000,000 to get the actual USDC amount
            earned_fees_usdc_raw = broker_account.get("earnedFeesUsdc", "0")
            earned_fees_usdc = float(earned_fees_usdc_raw) / 1_000_000  # Convert from micro-units
            
            flip_balance_raw = broker_account.get("flipBalance", "0")
            flip_balance = float(flip_balance_raw)
            
            accumulated = {
                "broker_address": self.broker_address,
                "idSs58": broker_account.get("idSs58"),
                "earned_fees_usdc": earned_fees_usdc,
                "earned_fees_usdc_raw": earned_fees_usdc_raw,
                "flip_balance": flip_balance,
                "bonded_flip_balance": float(broker_account.get("bondedFlipBalance", "0")),
                "withdrawal_address": broker_account.get("withdrawalAddress"),
                "alias": broker_account.get("alias"),
                "timestamp": datetime.datetime.now().isoformat(),
                "fees_by_asset": {
                    "USDC": earned_fees_usdc
                },
                "total_fees": earned_fees_usdc
            }
            
            return accumulated
            
        except Exception as e:
            logger.error(f"Error getting accumulated fees: {e}")
            return {}
    
    def fetch_balances(self) -> Dict[str, Any]:
        """
        Fetch balance data from Chainflip GraphQL API.
        
        PROCESS:
        1. Get accumulated fees from get_accumulated_fees() which queries GraphQL
        2. Extract earnedFeesUsdc (fees in USDC, converted from micro-units)
        3. Extract FLIP balance (native Chainflip token, if available)
        4. Store as balance entries for tracking
        
        FEE CAPTURE:
        - Direct capture from earnedFeesUsdc field (no fallback needed)
        - Fees are always available via GraphQL brokerAccountByIdSs58 query
        - Stored as USDC balance for daily tracking
        
        NOTE: If fees were unavailable, could use volume * 0.0055, but Chainflip
        provides direct fee data, so this fallback is not implemented.
        """
        try:
            accumulated = self.get_accumulated_fees()
            
            if not accumulated:
                logger.warning("No balance data retrieved")
                return {"balances": []}
            
            # Convert to balance format similar to relay tracker
            balances = []
            
            # Add USDC earned fees (primary fee capture)
            if "earned_fees_usdc" in accumulated:
                usdc_fees = accumulated["earned_fees_usdc"]
                balances.append({
                    "asset": "USDC",
                    "amount": accumulated.get("earned_fees_usdc_raw", "0"),
                    "amountFormatted": usdc_fees,
                    "amountUsd": usdc_fees
                })
            
            # Add FLIP balance if available (native Chainflip token)
            if "flip_balance" in accumulated and accumulated["flip_balance"] > 0:
                balances.append({
                    "asset": "FLIP",
                    "amount": str(int(accumulated["flip_balance"])),
                    "amountFormatted": accumulated["flip_balance"],
                    "amountUsd": 0  # Would need FLIP price to calculate USD value
                })
            
            logger.info(f"Successfully fetched data: {len(balances)} assets")
            return {"balances": balances, "raw_data": accumulated}
            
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
            # Skip TOTAL_VOLUME as it's a metric, not a balance
            if asset == 'TOTAL_VOLUME':
                continue
                
            cursor.execute('''
                INSERT INTO balances (
                    timestamp, asset, amount_raw, amount_formatted,
                    amount_usd, broker_address, raw_data
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (
                timestamp,
                asset,
                balance.get('amount', '0'),
                float(balance.get('amountFormatted', 0)),
                float(balance.get('amountUsd', 0)),
                self.broker_address,
                json.dumps(raw_data)
            ))
        
        # Calculate daily summary
        total_usd = sum(float(b.get('amountUsd', 0)) for b in balances if b.get('asset') != 'TOTAL_VOLUME')
        
        # Extract balances by asset type
        flip_balance = next((float(b['amountFormatted']) for b in balances 
                          if b.get('asset', '').upper() == 'FLIP'), 0)
        usdc_balance = next((float(b['amountFormatted']) for b in balances 
                           if b.get('asset', '').upper() == 'USDC'), 0)
        usdt_balance = next((float(b['amountFormatted']) for b in balances 
                           if b.get('asset', '').upper() == 'USDT'), 0)
        eth_balance = next((float(b['amountFormatted']) for b in balances 
                          if b.get('asset', '').upper() == 'ETH'), 0)
        btc_balance = next((float(b['amountFormatted']) for b in balances 
                          if b.get('asset', '').upper() == 'BTC'), 0)
        
        # Calculate daily increases
        today = datetime.date.today()
        yesterday = today - datetime.timedelta(days=1)
        
        # Get previous day's balances
        cursor.execute('''
            SELECT flip_balance, usdc_balance, usdt_balance, eth_balance, btc_balance 
            FROM daily_summary 
            WHERE date = ?
        ''', (yesterday,))
        
        prev_day = cursor.fetchone()
        
        # Calculate increases (positive values only, 0 if no increase or no previous day data)
        if prev_day and prev_day[0] is not None:
            flip_increase = max(0, flip_balance - prev_day[0])
        else:
            flip_increase = 0
            
        if prev_day and prev_day[1] is not None:
            usdc_increase = max(0, usdc_balance - prev_day[1])
        else:
            usdc_increase = 0
            
        if prev_day and prev_day[2] is not None:
            usdt_increase = max(0, usdt_balance - prev_day[2])
        else:
            usdt_increase = 0
            
        if prev_day and prev_day[3] is not None:
            eth_increase = max(0, eth_balance - prev_day[3])
        else:
            eth_increase = 0
            
        if prev_day and prev_day[4] is not None:
            btc_increase = max(0, btc_balance - prev_day[4])
        else:
            btc_increase = 0
        
        # Store daily summary
        cursor.execute('''
            INSERT OR REPLACE INTO daily_summary (
                date, total_usd_value, total_assets, flip_balance,
                usdc_balance, usdt_balance, eth_balance, btc_balance,
                flip_daily_increase, usdc_daily_increase, usdt_daily_increase,
                eth_daily_increase, btc_daily_increase
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            today, total_usd, len([b for b in balances if b.get('asset') != 'TOTAL_VOLUME']),
            flip_balance, usdc_balance, usdt_balance, eth_balance, btc_balance,
            flip_increase, usdc_increase, usdt_increase, eth_increase, btc_increase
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
            WHERE asset = ? 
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
    tracker = ChainflipTracker()
    
    # Run daily update
    tracker.run_daily_update()
    
    # Print recent summary
    print("\n=== Recent Daily Summary ===")
    summary = tracker.get_daily_summary(7)
    for day in summary:
        print(f"{day['date']}: ${day['total_usd_value']:.2f} USD "
              f"({day['total_assets']} assets)")
        if day.get('flip_daily_increase', 0) != 0 or day.get('usdc_daily_increase', 0) != 0:
            print(f"  Daily Increases: FLIP: {day.get('flip_daily_increase', 0):.6f}, "
                  f"USDC: {day.get('usdc_daily_increase', 0):.6f}, "
                  f"USDT: {day.get('usdt_daily_increase', 0):.6f}, "
                  f"ETH: {day.get('eth_daily_increase', 0):.6f}, "
                  f"BTC: {day.get('btc_daily_increase', 0):.6f}")

if __name__ == "__main__":
    main()

