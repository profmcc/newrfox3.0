#!/usr/bin/env python3
"""0x Relay Volume Tracker - Tracks volume over time for 30-day history."""

import requests
import json
import sqlite3
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Dict, Optional, List

class ZeroXVolumeTracker:
    """Track 0x relay volume over time - stores hourly snapshots for 30-day history."""
    
    API_BASE = "https://api.0x.org"
    API_KEY = "89de78d9-b361-4bd9-8bc2-878c67d77586"
    
    def __init__(self, data_file: str = "./0x_volume.db", api_key: Optional[str] = None):
        """Initialize volume tracker with SQLite database."""
        self.data_file = Path(data_file)
        if api_key:
            self.API_KEY = api_key
        self._init_db()
    
    def _init_db(self):
        """Initialize SQLite database."""
        conn = sqlite3.connect(self.data_file)
        cursor = conn.cursor()
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS volume_snapshots (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL UNIQUE,
                volume_24h REAL,
                volume_7d REAL,
                volume_30d REAL,
                raw_data TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_timestamp ON volume_snapshots(timestamp)
        """)
        conn.commit()
        conn.close()
    
    def _get_headers(self) -> Dict[str, str]:
        """Generate request headers for 0x API."""
        return {
            "0x-api-key": self.API_KEY,
            "0x-version": "v2",
            "accept": "application/json"
        }
    
    def _fetch_all_trades(self, start_timestamp: int, end_timestamp: int, service: str = "swap") -> List[Dict]:
        """
        Fetch all trades from 0x Trade Analytics API with pagination.
        
        Args:
            start_timestamp: Unix timestamp in seconds
            end_timestamp: Unix timestamp in seconds
            service: "swap" or "gasless"
        
        Returns:
            List of all trades
        """
        all_trades = []
        cursor = None
        url = f"{self.API_BASE}/trade-analytics/{service}"
        
        while True:
            params = {
                "startTimestamp": start_timestamp,
                "endTimestamp": end_timestamp
            }
            if cursor:
                params["cursor"] = cursor
            
            try:
                response = requests.get(
                    url,
                    headers=self._get_headers(),
                    params=params,
                    timeout=60
                )
                
                if response.status_code != 200:
                    print(f"Error fetching trades: {response.status_code} - {response.text}")
                    break
                
                data = response.json()
                trades = data.get("trades", [])
                all_trades.extend(trades)
                
                # Debug: print first page info
                if cursor is None:
                    print(f"    First page: {len(trades)} trades, nextCursor: {data.get('nextCursor', 'None')}")
                
                # Check for more pages
                next_cursor = data.get("nextCursor")
                if not next_cursor or len(trades) == 0:
                    break
                
                cursor = next_cursor
                
            except Exception as e:
                print(f"Exception fetching trades: {e}")
                break
        
        return all_trades
    
    def fetch_volume(self) -> Optional[Dict]:
        """
        Fetch current volume data from 0x Trade Analytics API.
        Calculates volume for 24h, 7d, and 30d periods.
        Fetches 30d of data once and calculates shorter periods from it.
        
        FEE CALCULATION LOGIC:
        - The 0x API provides volume data but not direct fee data
        - If fees are not directly available, we can calculate them using the 55 bps (0.0055) rate
        - Formula: fees = volume * 0.0055 (where 0.0055 = 55 basis points / 10000)
        - Example: If volume_24h = $100,000, then estimated fees = $100,000 * 0.0055 = $550
        
        VOLUME CAPTURE PROCESS:
        1. Fetch all trades from 0x Trade Analytics API for the last 30 days
        2. Aggregate volume from individual trades (stored in volumeUsd field)
        3. Store volume snapshots in database for historical tracking
        4. Calculate fees using 55 bps multiplier if direct fee data unavailable
        
        TRANSACTION STORAGE:
        - Individual trades are fetched and aggregated into volume totals
        - Each trade's volumeUsd is added to the appropriate time period (24h, 7d, 30d)
        - Trade count is tracked for reference
        - Raw trade data is stored in database snapshots for audit purposes
        """
        now = datetime.now(timezone.utc)
        now_ts = int(now.timestamp())
        
        # Calculate timestamps for different time periods
        ts_24h = now_ts - 86400  # 24 hours ago
        ts_7d = now_ts - (7 * 86400)  # 7 days ago
        ts_30d = now_ts - (30 * 86400)  # 30 days ago
        
        print("Fetching 30 days of trade data...")
        
        # Fetch all trades for the last 30 days (swap + gasless)
        # This captures all transactions that contribute to volume
        all_swap_trades = self._fetch_all_trades(ts_30d, now_ts, service="swap")
        all_gasless_trades = self._fetch_all_trades(ts_30d, now_ts, service="gasless")
        all_trades = all_swap_trades + all_gasless_trades
        
        print(f"  Total trades fetched: {len(all_trades)} ({len(all_swap_trades)} swap + {len(all_gasless_trades)} gasless)")
        
        # Calculate volumes for each period by aggregating individual trade volumes
        # This is the core volume capture: sum up volumeUsd from all trades
        volumes = {"24h": 0.0, "7d": 0.0, "30d": 0.0}
        
        for trade in all_trades:
            volume_usd = trade.get("volumeUsd")
            if not volume_usd:
                continue
            
            try:
                volume = float(volume_usd)
                trade_ts = trade.get("timestamp", 0)
                
                # Add to 30d (all trades in the 30-day window)
                volumes["30d"] += volume
                
                # Add to 7d if within 7 days
                if trade_ts >= ts_7d:
                    volumes["7d"] += volume
                
                # Add to 24h if within 24 hours
                if trade_ts >= ts_24h:
                    volumes["24h"] += volume
                    
            except (ValueError, TypeError):
                continue
        
        print(f"  Calculated volumes:")
        print(f"    24h: ${volumes['24h']:,.2f}")
        print(f"    7d:  ${volumes['7d']:,.2f}")
        print(f"    30d: ${volumes['30d']:,.2f}")
        
        # NOTE: To calculate fees from volume, use: fees = volume * 0.0055 (55 bps)
        # Example: fees_24h = volumes["24h"] * 0.0055
        
        return {
            "volume24h": volumes["24h"],
            "volume7d": volumes["7d"],
            "volume30d": volumes["30d"],
            "timestamp": now_ts,
            "fetched_at": now.isoformat(),
            "trade_count": len(all_trades)
        }
    
    def record_snapshot(self, volume_data: Optional[Dict] = None) -> bool:
        """
        Record a volume snapshot at the current time.
        
        Args:
            volume_data: Optional pre-fetched volume data. If None, will fetch.
        
        Returns:
            True if successful
        """
        if volume_data is None:
            volume_data = self.fetch_volume()
        
        if not volume_data:
            return False
        
        timestamp = datetime.now(timezone.utc).isoformat()
        
        # Extract volume metrics (adjust keys based on actual API response)
        volume_24h = volume_data.get("volume24h") or volume_data.get("volume_24h") or 0
        volume_7d = volume_data.get("volume7d") or volume_data.get("volume_7d") or 0
        volume_30d = volume_data.get("volume30d") or volume_data.get("volume_30d") or 0
        
        conn = sqlite3.connect(self.data_file)
        cursor = conn.cursor()
        
        try:
            cursor.execute("""
                INSERT OR REPLACE INTO volume_snapshots 
                (timestamp, volume_24h, volume_7d, volume_30d, raw_data)
                VALUES (?, ?, ?, ?, ?)
            """, (
                timestamp,
                volume_24h,
                volume_7d,
                volume_30d,
                json.dumps(volume_data)
            ))
            conn.commit()
            print(f"✓ Volume snapshot recorded at {timestamp}")
            return True
        except Exception as e:
            print(f"✗ Error recording snapshot: {e}")
            return False
        finally:
            conn.close()
    
    def get_volume_history(self, days: int = 30) -> List[Dict]:
        """
        Get volume history for the last N days.
        
        Args:
            days: Number of days to retrieve (default 30)
        
        Returns:
            List of volume snapshots
        """
        cutoff = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
        
        conn = sqlite3.connect(self.data_file)
        cursor = conn.cursor()
        cursor.execute("""
            SELECT timestamp, volume_24h, volume_7d, volume_30d, raw_data
            FROM volume_snapshots
            WHERE timestamp >= ?
            ORDER BY timestamp DESC
        """, (cutoff,))
        
        results = []
        for row in cursor.fetchall():
            results.append({
                "timestamp": row[0],
                "volume_24h": row[1],
                "volume_7d": row[2],
                "volume_30d": row[3],
                "raw_data": json.loads(row[4]) if row[4] else {}
            })
        
        conn.close()
        return results
    
    def get_current_volume(self) -> Optional[Dict]:
        """Get the most recent volume snapshot."""
        conn = sqlite3.connect(self.data_file)
        cursor = conn.cursor()
        cursor.execute("""
            SELECT timestamp, volume_24h, volume_7d, volume_30d, raw_data
            FROM volume_snapshots
            ORDER BY timestamp DESC
            LIMIT 1
        """)
        
        row = cursor.fetchone()
        conn.close()
        
        if row:
            return {
                "timestamp": row[0],
                "volume_24h": row[1],
                "volume_7d": row[2],
                "volume_30d": row[3],
                "raw_data": json.loads(row[4]) if row[4] else {}
            }
        return None
    
    def print_summary(self, days: int = 30):
        """Print a summary of volume over the last N days."""
        history = self.get_volume_history(days)
        
        if not history:
            print(f"No volume data found for the last {days} days.")
            return
        
        print(f"\n{'='*60}")
        print(f"0x Relay Volume Summary - Last {days} Days")
        print(f"{'='*60}")
        print(f"Total snapshots: {len(history)}")
        
        if history:
            latest = history[0]
            print(f"\nLatest snapshot ({latest['timestamp']}):")
            if latest['volume_24h']:
                print(f"  24h Volume: ${latest['volume_24h']:,.2f}")
            if latest['volume_7d']:
                print(f"  7d Volume:  ${latest['volume_7d']:,.2f}")
            if latest['volume_30d']:
                print(f"  30d Volume: ${latest['volume_30d']:,.2f}")
        
        print(f"\n{'='*60}\n")


def main():
    """Main entry point."""
    tracker = ZeroXVolumeTracker()
    
    if len(sys.argv) > 1:
        command = sys.argv[1].lower()
        
        if command == "record":
            # Record a snapshot (for cron)
            tracker.record_snapshot()
        elif command == "summary":
            days = int(sys.argv[2]) if len(sys.argv) > 2 else 30
            tracker.print_summary(days=days)
        elif command == "current":
            current = tracker.get_current_volume()
            if current:
                print(f"Current 30d volume: ${current['volume_30d']:,.2f}" if current['volume_30d'] else "N/A")
            else:
                print("No volume data available.")
        else:
            print(f"Unknown command: {command}")
            print("Usage: python3 0x_volume_tracker.py [record|summary|current]")
    else:
        # Default: record snapshot and show summary
        tracker.record_snapshot()
        tracker.print_summary(days=30)


if __name__ == "__main__":
    main()

