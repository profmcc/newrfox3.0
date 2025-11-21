"""
Portals Volume Tracker for ShapeShift

Tracks ShapeShift FOX token volume on Portals across all networks.
Stores hourly snapshots in SQLite database for historical analysis.

Setup:
    pip install -r requirements.txt

Usage:
    # Record a snapshot
    python portals_volume_tracker.py record
    
    # View summary (last 30 days)
    python portals_volume_tracker.py summary
    
    # View summary for specific days
    python portals_volume_tracker.py summary 7
    
    # Default: record and show 7-day summary
    python portals_volume_tracker.py

Cron (hourly):
    0 * * * * cd /path/to/script && /usr/bin/python3 portals_volume_tracker.py record
"""

import requests
import json
import sqlite3
from datetime import datetime, timedelta, UTC
from pathlib import Path
from typing import Dict, Optional, List

class PortalsVolumeTracker:
    """Track ShapeShift volume on Portals over time - stores hourly snapshots for 30-day history."""
    
    BASE_URL = "https://api.portals.fi/v2"
    API_KEY = "43eb940c-29a6-468a-9790-9323964841e4"
    
    # Known ShapeShift FOX token addresses across networks (for strict filtering)
    SHAPESHIFT_FOX_ADDRESSES = {
        "ethereum": "0xc770eefad204b5180df6a14ee197d99d808ee52d",
        "arbitrum": "0xf929de51d91c77e42f5090069e0ad7a09e513c73",
        "optimism": "0xf1a0da3367bc7aa04f8d94ba57b862ff37ced174",
        "polygon": "0x65a05db8322701724c197af82c9cae41195b0aa8",
        "gnosis": "0x21a42669643f45bc0e086b8fc2ed70c23d67509d",
    }
    
    def __init__(self, data_file: str = "./portals_volume.db", strict_filter: bool = True):
        """
        Initialize volume tracker with SQLite database.
        
        Args:
            data_file: Path to SQLite database file
            strict_filter: If True, only count tokens matching known ShapeShift addresses
        """
        self.data_file = Path(data_file)
        self.strict_filter = strict_filter
        self._init_db()
    
    def _init_db(self):
        """Initialize SQLite database."""
        conn = sqlite3.connect(self.data_file)
        cursor = conn.cursor()
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS volume_snapshots (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL UNIQUE,
                volume_1d REAL,
                volume_7d REAL,
                total_volume_1d REAL,
                total_volume_7d REAL,
                network_breakdown TEXT,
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
        """Generate request headers with API key."""
        return {
            "accept": "application/json",
            "accept-language": "en-US,en;q=0.9",
            "authorization": f"Bearer {self.API_KEY}",
            "user-agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"
        }
    
    def _is_shapeshift_token(self, token: Dict) -> bool:
        """
        Check if a token is a ShapeShift FOX token by matching known addresses.
        
        Args:
            token: Token data from API
        
        Returns:
            True if token matches known ShapeShift addresses
        """
        network = token.get("network", "").lower()
        address = token.get("address", "").lower()
        
        # Check if address matches known ShapeShift FOX address for this network
        expected_address = self.SHAPESHIFT_FOX_ADDRESSES.get(network, "").lower()
        if expected_address and address == expected_address:
            return True
        
        # Also check if it's in the addresses object (cross-chain references)
        addresses = token.get("addresses", {})
        for net, addr in addresses.items():
            if net.lower() == network and addr.lower() == expected_address:
                return True
        
        return False
    
    def fetch_volume(self) -> Optional[Dict]:
        """
        Fetch current volume data for ShapeShift FOX tokens across all networks.
        
        VOLUME CAPTURE LOGIC:
        - PRIMARY: Capture volume directly from Portals API
        - Searches for ShapeShift FOX tokens across all networks (Ethereum, Arbitrum, Optimism, Polygon, Gnosis)
        - Aggregates volumeUsd1d and volumeUsd7d from token metrics
        - Volume is captured per-network and then summed for totals
        
        FEE CALCULATION:
        - Portals API provides volume but not direct fee data
        - If fees are needed, calculate using: fees = volume * 0.0055 (55 bps)
        - Example: If total_volume_1d = $50,000, then estimated fees = $50,000 * 0.0055 = $275
        
        STORAGE:
        - Volume snapshots stored with timestamp for historical tracking
        - Network breakdown preserved for per-network analysis
        - Daily aggregation tracks 1d and 7d volumes
        
        Returns:
            Dictionary with aggregated volume data
        """
        try:
            # Search for ShapeShift tokens
            url = f"{self.BASE_URL}/tokens"
            params = {
                "search": "shapeshift",
                "limit": 100
            }
            
            response = requests.get(
                url,
                headers=self._get_headers(),
                params=params,
                timeout=10
            )
            
            if response.status_code != 200:
                print(f"Error: API returned status {response.status_code}")
                print(f"Response: {response.text[:200]}")
                return None
            
            data = response.json()
            all_tokens = data.get("tokens", [])
            
            # Explicitly filter to ensure we only count ShapeShift tokens
            if self.strict_filter:
                # Strict mode: Only count tokens matching known ShapeShift FOX addresses
                shapeshift_tokens = [
                    token for token in all_tokens
                    if self._is_shapeshift_token(token)
                ]
            else:
                # Lenient mode: Filter by symbol "FOX" OR name contains "ShapeShift"
                shapeshift_tokens = [
                    token for token in all_tokens
                    if token.get("symbol", "").upper() == "FOX" 
                    or "shapeshift" in token.get("name", "").lower()
                ]
            
            if not shapeshift_tokens:
                print("No ShapeShift tokens found")
                return None
            
            # Log what we're tracking for transparency
            print(f"Tracking {len(shapeshift_tokens)} ShapeShift token(s):")
            for token in shapeshift_tokens:
                print(f"  - {token.get('name')} ({token.get('symbol')}) on {token.get('network')}")
            
            # Aggregate volume across all networks
            # This is the core volume capture: sum up volumeUsd from all ShapeShift FOX tokens
            total_volume_1d = 0.0
            total_volume_7d = 0.0
            network_breakdown = {}
            
            for token in shapeshift_tokens:
                network = token.get("network", "unknown")
                metrics = token.get("metrics", {})
                # Extract volume metrics from API response
                volume_1d = float(metrics.get("volumeUsd1d", 0) or 0)
                volume_7d = float(metrics.get("volumeUsd7d", 0) or 0)
                
                # Sum volumes for totals
                total_volume_1d += volume_1d
                total_volume_7d += volume_7d
                
                # Track per-network breakdown
                if network not in network_breakdown:
                    network_breakdown[network] = {"volume_1d": 0.0, "volume_7d": 0.0}
                
                network_breakdown[network]["volume_1d"] += volume_1d
                network_breakdown[network]["volume_7d"] += volume_7d
            
            # NOTE: To calculate fees from volume, use: fees = volume * 0.0055 (55 bps)
            # Example: fees_1d = total_volume_1d * 0.0055
            
            return {
                "total_volume_1d": total_volume_1d,
                "total_volume_7d": total_volume_7d,
                "network_breakdown": network_breakdown,
                "token_count": len(shapeshift_tokens),
                "raw_data": data
            }
            
        except requests.exceptions.RequestException as e:
            print(f"Error fetching volume data: {e}")
            return None
        except Exception as e:
            print(f"Unexpected error: {e}")
            return None
    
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
        
        timestamp = datetime.now(UTC).isoformat()
        
        # Extract volume metrics
        total_volume_1d = volume_data.get("total_volume_1d", 0)
        total_volume_7d = volume_data.get("total_volume_7d", 0)
        network_breakdown = volume_data.get("network_breakdown", {})
        
        # Calculate average per-network volumes for display
        network_count = len(network_breakdown)
        avg_volume_1d = total_volume_1d / network_count if network_count > 0 else 0
        avg_volume_7d = total_volume_7d / network_count if network_count > 0 else 0
        
        conn = sqlite3.connect(self.data_file)
        cursor = conn.cursor()
        
        try:
            cursor.execute("""
                INSERT OR REPLACE INTO volume_snapshots 
                (timestamp, volume_1d, volume_7d, total_volume_1d, total_volume_7d, network_breakdown, raw_data)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                timestamp,
                avg_volume_1d,
                avg_volume_7d,
                total_volume_1d,
                total_volume_7d,
                json.dumps(network_breakdown),
                json.dumps(volume_data.get("raw_data", {}))
            ))
            conn.commit()
            print(f"✓ Volume snapshot recorded at {timestamp}")
            print(f"  Total 1d volume: ${total_volume_1d:,.2f}")
            print(f"  Total 7d volume: ${total_volume_7d:,.2f}")
            print(f"  Networks: {', '.join(network_breakdown.keys())}")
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
        cutoff = (datetime.now(UTC) - timedelta(days=days)).isoformat()
        
        conn = sqlite3.connect(self.data_file)
        cursor = conn.cursor()
        cursor.execute("""
            SELECT timestamp, volume_1d, volume_7d, total_volume_1d, total_volume_7d, network_breakdown, raw_data
            FROM volume_snapshots
            WHERE timestamp >= ?
            ORDER BY timestamp DESC
        """, (cutoff,))
        
        results = []
        for row in cursor.fetchall():
            results.append({
                "timestamp": row[0],
                "volume_1d": row[1],
                "volume_7d": row[2],
                "total_volume_1d": row[3],
                "total_volume_7d": row[4],
                "network_breakdown": json.loads(row[5]) if row[5] else {},
                "raw_data": json.loads(row[6]) if row[6] else {}
            })
        
        conn.close()
        return results
    
    def get_current_volume(self) -> Optional[Dict]:
        """Get the most recent volume snapshot."""
        conn = sqlite3.connect(self.data_file)
        cursor = conn.cursor()
        cursor.execute("""
            SELECT timestamp, volume_1d, volume_7d, total_volume_1d, total_volume_7d, network_breakdown, raw_data
            FROM volume_snapshots
            ORDER BY timestamp DESC
            LIMIT 1
        """)
        
        row = cursor.fetchone()
        conn.close()
        
        if row:
            return {
                "timestamp": row[0],
                "volume_1d": row[1],
                "volume_7d": row[2],
                "total_volume_1d": row[3],
                "total_volume_7d": row[4],
                "network_breakdown": json.loads(row[5]) if row[5] else {},
                "raw_data": json.loads(row[6]) if row[6] else {}
            }
        return None
    
    def print_summary(self, days: int = 30):
        """Print a summary of volume over the last N days."""
        history = self.get_volume_history(days)
        
        if not history:
            print(f"No volume data found for the last {days} days.")
            return
        
        print(f"\n{'='*60}")
        print(f"Portals ShapeShift Volume Summary - Last {days} Days")
        print(f"{'='*60}")
        print(f"Total snapshots: {len(history)}")
        
        if history:
            latest = history[0]
            print(f"\nLatest snapshot ({latest['timestamp']}):")
            print(f"  Total 1d Volume: ${latest['total_volume_1d']:,.2f}")
            print(f"  Total 7d Volume: ${latest['total_volume_7d']:,.2f}")
            
            if latest['network_breakdown']:
                print(f"\n  Network Breakdown:")
                for network, volumes in latest['network_breakdown'].items():
                    print(f"    {network}:")
                    print(f"      1d: ${volumes['volume_1d']:,.2f}")
                    print(f"      7d: ${volumes['volume_7d']:,.2f}")
        
        # Calculate averages if we have multiple snapshots
        if len(history) > 1:
            avg_1d = sum(h['total_volume_1d'] for h in history) / len(history)
            avg_7d = sum(h['total_volume_7d'] for h in history) / len(history)
            print(f"\n  Average over period:")
            print(f"    Avg 1d Volume: ${avg_1d:,.2f}")
            print(f"    Avg 7d Volume: ${avg_7d:,.2f}")
        
        print(f"\n{'='*60}\n")

# Example usage
if __name__ == "__main__":
    import sys
    
    tracker = PortalsVolumeTracker()
    
    if len(sys.argv) > 1 and sys.argv[1] == "record":
        # Record a snapshot (run this hourly via cron)
        tracker.record_snapshot()
    elif len(sys.argv) > 1 and sys.argv[1] == "summary":
        # View summary
        days = int(sys.argv[2]) if len(sys.argv) > 2 else 30
        tracker.print_summary(days=days)
    else:
        # Default: record and show summary
        tracker.record_snapshot()
        tracker.print_summary(days=7)

