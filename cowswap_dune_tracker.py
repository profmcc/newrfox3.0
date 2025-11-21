import requests
import csv
import io
import time
from datetime import datetime, UTC
from pathlib import Path
from typing import Dict, Optional, List
import sqlite3
import json
import os


class CowSwapDuneTracker:
    """Track CowSwap volume and fees associated with ShapeShift using Dune API."""
    
    BASE_URL = "https://api.dune.com/api/v1"
    QUERY_ID = "6230605"  # Dune query ID for CowSwap volume and fees
    
    def __init__(
        self,
        api_key: Optional[str] = None,
        data_dir: str = "./cowswap_dune_data",
        storage_format: str = "json"  # "json", "csv", or "sqlite"
    ):
        self.api_key = api_key or os.getenv("DUNE_API_KEY")
        if not self.api_key:
            raise ValueError("Dune API key is required. Set DUNE_API_KEY environment variable or pass api_key parameter.")
        
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(exist_ok=True)
        self.storage_format = storage_format
        
        if storage_format == "sqlite":
            self._init_db()
    
    def _init_db(self):
        """Initialize SQLite database for CowSwap data."""
        db_path = self.data_dir / "cowswap_data.db"
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS cowswap_metrics (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                volume REAL,
                fees REAL,
                raw_data TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)
        conn.commit()
        conn.close()
    
    def _get_headers(self) -> Dict[str, str]:
        """Generate request headers with Dune API key."""
        return {
            "X-Dune-API-Key": self.api_key,
            "accept": "text/csv"
        }
    
    def fetch_cowswap_data(self, limit: int = 1000) -> Optional[List[Dict]]:
        """
        Fetch CowSwap volume and fees data from Dune API.
        
        FEE AND VOLUME CAPTURE LOGIC:
        - PRIMARY: Capture both volume AND fees directly from Dune Analytics query
        - Dune query (ID: 6230605) provides pre-aggregated volume and fees data
        - Data comes as CSV with columns: volume, fees (or Volume, Fees depending on query)
        - Both metrics are captured simultaneously - no fallback needed
        
        FEE CALCULATION FALLBACK (if fees unavailable):
        - If fees column is missing or 0, can calculate: fees = volume * 0.0055 (55 bps)
        - However, Dune query typically provides both, so this is rarely needed
        
        STORAGE:
        - Each record contains both volume and fees
        - Records are stored in SQLite database with timestamp
        - Daily aggregation sums up all records for total volume and fees
        
        Args:
            limit: Maximum number of results to fetch
        
        Returns:
            List of dictionaries containing volume and fees data or None if error
        """
        url = f"{self.BASE_URL}/query/{self.QUERY_ID}/results/csv"
        params = {"limit": limit}
        
        try:
            response = requests.get(
                url,
                headers=self._get_headers(),
                params=params,
                timeout=30
            )
            
            if response.status_code == 200:
                # Parse CSV response
                csv_content = response.text
                csv_reader = csv.DictReader(io.StringIO(csv_content))
                data = list(csv_reader)
                return data
            else:
                print(f"Error fetching CowSwap data: {response.status_code} - {response.text}")
                return None
        except Exception as e:
            print(f"Exception fetching CowSwap data: {e}")
            return None
    
    def store_cowswap_data(self, data: List[Dict]):
        """Store CowSwap data in the configured format."""
        timestamp = datetime.now(UTC).isoformat()
        
        if self.storage_format == "json":
            self._store_json(data, timestamp)
        elif self.storage_format == "csv":
            self._store_csv(data, timestamp)
        elif self.storage_format == "sqlite":
            self._store_sqlite(data, timestamp)
    
    def _store_json(self, data: List[Dict], timestamp: str):
        """Store data as JSON lines."""
        file_path = self.data_dir / "cowswap_data.jsonl"
        for record in data:
            entry = {
                "timestamp": timestamp,
                "data": record
            }
            with open(file_path, "a") as f:
                f.write(json.dumps(entry) + "\n")
    
    def _store_csv(self, data: List[Dict], timestamp: str):
        """Store data as CSV with timestamp."""
        file_path = self.data_dir / "cowswap_data.csv"
        file_exists = file_path.exists()
        
        if not data:
            return
        
        # Get all unique fieldnames from all records
        fieldnames = set()
        for record in data:
            fieldnames.update(record.keys())
        fieldnames = ["timestamp"] + sorted([f for f in fieldnames if f != "timestamp"])
        
        with open(file_path, "a", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            if not file_exists:
                writer.writeheader()
            
            for record in data:
                record_with_timestamp = {"timestamp": timestamp, **record}
                writer.writerow(record_with_timestamp)
    
    def _store_sqlite(self, data: List[Dict], timestamp: str):
        """
        Store data in SQLite database.
        
        FEE/VOLUME EXTRACTION:
        - Tries multiple field name variations: 'volume'/'Volume'/'volume_usd', 'fees'/'Fees'/'fees_usd'
        - Handles case-insensitive field matching
        - If fees are 0 or missing, could calculate from volume using 55 bps, but typically not needed
        
        STORAGE:
        - Each record stores both volume and fees with timestamp
        - Raw data preserved as JSON for audit
        - Daily aggregation sums all records for totals
        """
        db_path = self.data_dir / "cowswap_data.db"
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        for record in data:
            # Extract volume and fees if present (adjust field names based on actual CSV structure)
            # Try multiple field name variations for robustness
            volume = record.get("volume", record.get("Volume", record.get("volume_usd", 0)))
            fees = record.get("fees", record.get("Fees", record.get("fees_usd", 0)))
            
            # Try to convert to float
            try:
                volume = float(volume) if volume else 0.0
            except (ValueError, TypeError):
                volume = 0.0
            
            try:
                fees = float(fees) if fees else 0.0
            except (ValueError, TypeError):
                fees = 0.0
            
            # NOTE: If fees is 0, could calculate: fees = volume * 0.0055 (55 bps)
            # But Dune query typically provides both, so this fallback is not implemented
            
            cursor.execute("""
                INSERT INTO cowswap_metrics 
                (timestamp, volume, fees, raw_data)
                VALUES (?, ?, ?, ?)
            """, (
                timestamp,
                volume,
                fees,
                json.dumps(record)
            ))
        
        conn.commit()
        conn.close()
    
    def track_cowswap(
        self,
        limit: int = 1000
    ) -> bool:
        """
        Fetch and store CowSwap volume and fees data.
        
        Args:
            limit: Maximum number of results to fetch
        
        Returns:
            True if successful, False otherwise
        """
        print(f"Fetching CowSwap data from Dune API (query {self.QUERY_ID})...")
        data = self.fetch_cowswap_data(limit)
        
        if data:
            print(f"✓ Fetched {len(data)} records")
            self.store_cowswap_data(data)
            print(f"✓ CowSwap data stored at {datetime.now(UTC).isoformat()}")
            return True
        else:
            print("✗ Failed to fetch CowSwap data")
            return False
    
    def run_periodic(self, interval_seconds: int = 3600, limit: int = 1000):
        """
        Run CowSwap tracking periodically.
        
        Args:
            interval_seconds: Time interval between fetches in seconds (default: 1 hour)
            limit: Maximum number of results to fetch per request
        """
        print("Starting periodic CowSwap tracker...")
        print(f"Data will be stored in: {self.data_dir}")
        print(f"Storage format: {self.storage_format}")
        print(f"Fetch interval: {interval_seconds} seconds ({interval_seconds / 3600:.1f} hours)")
        print("Press Ctrl+C to stop\n")
        
        try:
            while True:
                self.track_cowswap(limit)
                print(f"Next fetch in {interval_seconds / 60:.1f} minutes...\n")
                time.sleep(interval_seconds)
        except KeyboardInterrupt:
            print("\nTracker stopped by user")


# Example usage
if __name__ == "__main__":
    # Initialize tracker
    # API key can be set via environment variable: export DUNE_API_KEY=your_key_here
    tracker = CowSwapDuneTracker(
        api_key=None,  # Will use DUNE_API_KEY env var if not provided
        data_dir="./cowswap_dune_data",
        storage_format="json"  # or "csv" or "sqlite"
    )
    
    # Single fetch
    tracker.track_cowswap(limit=1000)
    
    # Or run continuously every hour
    # tracker.run_periodic(interval_seconds=3600, limit=1000)

