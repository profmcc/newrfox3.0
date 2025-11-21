#!/usr/bin/env python3
"""
RFox Super Tracker - Unified API for all 6 affiliate trackers

This script runs all affiliate trackers and stores daily aggregated data in CSV files.
Each tracker gets its own CSV file with daily totals/values.

UNIFIED FEE/VOLUME CAPTURE STRATEGY:

Each tracker follows a consistent pattern for capturing fees and volume:

1. FEE CAPTURE (Priority Order):
   a) PRIMARY: Capture fees directly from API if available
      - 0x: No direct fees, uses volume * 0.0055 (55 bps)
      - ButterSwap: Captures from dashboard 'fees' field, falls back to RPC contract call
      - Chainflip: Direct capture from earnedFeesUsdc (GraphQL)
      - CowSwap: Direct capture from Dune query (both volume and fees)
      - Portals: No direct fees, uses volume * 0.0055 (55 bps)
      - Relay: Direct balance capture
   
   b) FALLBACK: If fees unavailable, calculate from volume using 55 bps
      - Formula: fees = volume * 0.0055 (where 0.0055 = 55 basis points / 10000)
      - Used when: API doesn't provide fee data directly
   
   c) VOLUME-BASED: If can't capture fees, store transactions and aggregate volume
      - Store individual transactions/records
      - Sum up volumeUsd from all transactions
      - Then apply 55 bps multiplier: fees = total_volume * 0.0055

2. VOLUME CAPTURE:
   - Capture volume over specified periods (24h, 7d, 30d, etc.)
   - Store volume snapshots in database for historical tracking
   - Aggregate individual transactions/records to get totals
   - Volume is stored separately from fees for flexibility

3. STORAGE PROCESS:
   - Each tracker maintains its own SQLite database for detailed history
   - Daily aggregated totals stored in CSV files for easy analysis
   - Raw data preserved for audit and debugging
   - Daily increases calculated by comparing current to previous day

Trackers:
1. 0x Volume Tracker - tracks 0x relay volume (fees = volume * 0.0055)
2. ButterSwap Tracker - tracks ButterSwap affiliate balances (fees from API or RPC)
3. Chainflip Tracker - tracks Chainflip broker balances (fees from earnedFeesUsdc)
4. CowSwap Dune Tracker - tracks CowSwap volume/fees from Dune (both provided)
5. Portals Volume Tracker - tracks Portals volume (fees = volume * 0.0055)
6. Relay Tracker - tracks Relay.link balances (direct balance capture)
"""

import sys
import os
import csv
import json
from datetime import datetime, date, UTC
from pathlib import Path
from typing import Dict, List, Optional, Any
import traceback
import importlib.util

# Get the directory where this script is located
SCRIPT_DIR = Path(__file__).parent.absolute()

# Add current directory to path to import trackers
sys.path.insert(0, str(SCRIPT_DIR))

# Import 0x tracker (can't use normal import due to leading number)
spec_0x = importlib.util.spec_from_file_location(
    "zero_x_volume_tracker", 
    SCRIPT_DIR / "0x_volume_tracker.py"
)
zero_x_module = importlib.util.module_from_spec(spec_0x)
spec_0x.loader.exec_module(zero_x_module)
ZeroXVolumeTracker = zero_x_module.ZeroXVolumeTracker

# Import other trackers normally
from butterswap_tracker import ButterSwapTracker
from chainflip_tracker import ChainflipTracker
from cowswap_dune_tracker import CowSwapDuneTracker
from portals_volume_tracker import PortalsVolumeTracker

# Try importing relay_tracker from current dir, fallback to parent
try:
    from relay_tracker import RelayTracker
except ImportError:
    # Try parent directory
    parent_dir = SCRIPT_DIR.parent
    sys.path.insert(0, str(parent_dir))
    from relay_tracker import RelayTracker


class RFoxSuperTracker:
    """Unified tracker that runs all affiliate trackers and stores daily data in CSV."""
    
    def __init__(self, csv_dir: str = "./csv_data"):
        """
        Initialize super tracker.
        
        Args:
            csv_dir: Directory to store CSV files
        """
        self.csv_dir = Path(csv_dir)
        self.csv_dir.mkdir(exist_ok=True)
        
        # Initialize all trackers
        self.trackers = {
            "0x": ZeroXVolumeTracker(data_file="./0x_volume.db"),
            "butterswap": ButterSwapTracker(db_path="butterswap_balances.db"),
            "chainflip": ChainflipTracker(db_path="chainflip_balances.db"),
            "cowswap": CowSwapDuneTracker(
                api_key=os.getenv("DUNE_API_KEY"),
                data_dir="./cowswap_dune_data",
                storage_format="sqlite"
            ),
            "portals": PortalsVolumeTracker(data_file="./portals_volume.db"),
            "relay": RelayTracker(db_path="relay_balances.db")
        }
        
        # Define CSV file paths for each tracker
        self.csv_files = {
            "0x": self.csv_dir / "0x_volume_daily.csv",
            "butterswap": self.csv_dir / "butterswap_balances_daily.csv",
            "chainflip": self.csv_dir / "chainflip_balances_daily.csv",
            "cowswap": self.csv_dir / "cowswap_volume_daily.csv",
            "portals": self.csv_dir / "portals_volume_daily.csv",
            "relay": self.csv_dir / "relay_balances_daily.csv"
        }
        
        # Initialize CSV files with headers
        self._init_csv_files()
    
    def _init_csv_files(self):
        """Initialize CSV files with headers if they don't exist."""
        headers = {
            "0x": ["date", "volume_24h", "volume_7d", "volume_30d", "trade_count"],
            "butterswap": ["date", "total_usd_value", "usdc_balance", "usdt_balance", 
                          "eth_balance", "usdc_daily_increase", "usdt_daily_increase", 
                          "eth_daily_increase"],
            "chainflip": ["date", "total_usd_value", "flip_balance", "usdc_balance", 
                         "usdt_balance", "eth_balance", "btc_balance", "flip_daily_increase",
                         "usdc_daily_increase", "usdt_daily_increase", "eth_daily_increase",
                         "btc_daily_increase"],
            "cowswap": ["date", "volume", "fees", "record_count"],
            "portals": ["date", "total_volume_1d", "total_volume_7d", "network_count"],
            "relay": ["date", "total_usd_value", "eth_balance", "usdc_balance", 
                     "usdt_balance", "wbtc_balance", "eth_daily_increase", 
                     "usdc_daily_increase", "usdt_daily_increase", "wbtc_daily_increase"]
        }
        
        for tracker_name, csv_path in self.csv_files.items():
            if not csv_path.exists():
                with open(csv_path, 'w', newline='') as f:
                    writer = csv.writer(f)
                    writer.writerow(headers[tracker_name])
    
    def _update_csv(self, tracker_name: str, data: Dict[str, Any]):
        """
        Update CSV file for a tracker with today's data.
        
        Args:
            tracker_name: Name of the tracker
            data: Dictionary with data to write
        """
        csv_path = self.csv_files[tracker_name]
        today = date.today().isoformat()
        
        # Prepare row data
        row_data = {"date": today}
        row_data.update(data)
        
        # Get fieldnames from headers dict
        headers = {
            "0x": ["date", "volume_24h", "volume_7d", "volume_30d", "trade_count"],
            "butterswap": ["date", "total_usd_value", "usdc_balance", "usdt_balance", 
                          "eth_balance", "usdc_daily_increase", "usdt_daily_increase", 
                          "eth_daily_increase"],
            "chainflip": ["date", "total_usd_value", "flip_balance", "usdc_balance", 
                         "usdt_balance", "eth_balance", "btc_balance", "flip_daily_increase",
                         "usdc_daily_increase", "usdt_daily_increase", "eth_daily_increase",
                         "btc_daily_increase"],
            "cowswap": ["date", "volume", "fees", "record_count"],
            "portals": ["date", "total_volume_1d", "total_volume_7d", "network_count"],
            "relay": ["date", "total_usd_value", "eth_balance", "usdc_balance", 
                     "usdt_balance", "wbtc_balance", "eth_daily_increase", 
                     "usdc_daily_increase", "usdt_daily_increase", "wbtc_daily_increase"]
        }
        fieldnames = headers[tracker_name]
        
        # Ensure all fields are present in row_data (fill missing with 0 or empty string)
        for field in fieldnames:
            if field not in row_data:
                row_data[field] = 0 if field != "date" else today
        
        # Check if today's entry already exists
        rows = []
        entry_exists = False
        
        if csv_path.exists() and csv_path.stat().st_size > 0:
            with open(csv_path, 'r') as f:
                reader = csv.DictReader(f)
                for row in reader:
                    if row.get('date') == today:
                        rows.append(row_data)  # Replace with new data
                        entry_exists = True
                    else:
                        rows.append(row)
        
        # If entry doesn't exist, append it
        if not entry_exists:
            rows.append(row_data)
        
        # Write all rows back
        with open(csv_path, 'w', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(rows)
    
    def run_0x_tracker(self) -> Dict[str, Any]:
        """
        Run 0x volume tracker and return daily data.
        
        PROCESS:
        1. Fetch all trades from 0x Trade Analytics API (last 30 days)
        2. Aggregate volume from individual trades (sum volumeUsd)
        3. Store volume snapshots in database
        4. Calculate fees using: fees = volume * 0.0055 (55 bps)
        
        FEE CALCULATION:
        - 0x API provides volume but not direct fee data
        - Fees calculated from volume: fees_24h = volume_24h * 0.0055
        - This is the standard approach when direct fees unavailable
        """
        print("\n[0x] Fetching volume data...")
        try:
            tracker = self.trackers["0x"]
            volume_data = tracker.fetch_volume()
            
            if volume_data:
                # Record snapshot (stores in database for historical tracking)
                tracker.record_snapshot(volume_data)
                
                # Prepare CSV data with volume metrics
                # NOTE: To get fees, multiply volume by 0.0055 (55 bps)
                # Example: fees_24h = volume_24h * 0.0055
                csv_data = {
                    "volume_24h": volume_data.get("volume24h", 0),
                    "volume_7d": volume_data.get("volume7d", 0),
                    "volume_30d": volume_data.get("volume30d", 0),
                    "trade_count": volume_data.get("trade_count", 0)  # Number of transactions aggregated
                }
                
                self._update_csv("0x", csv_data)
                print(f"[0x] ✓ Updated CSV: 24h=${csv_data['volume_24h']:,.2f}, "
                      f"7d=${csv_data['volume_7d']:,.2f}, 30d=${csv_data['volume_30d']:,.2f}")
                return csv_data
            else:
                print("[0x] ✗ Failed to fetch volume data")
                return {}
        except Exception as e:
            print(f"[0x] ✗ Error: {e}")
            traceback.print_exc()
            return {}
    
    def run_butterswap_tracker(self) -> Dict[str, Any]:
        """Run ButterSwap tracker and return daily data."""
        print("\n[ButterSwap] Fetching balance data...")
        try:
            tracker = self.trackers["butterswap"]
            data = tracker.fetch_balances()
            tracker.store_balances(data)
            
            # Get today's summary
            summary = tracker.get_daily_summary(days=1)
            if summary:
                day_data = summary[0]
                csv_data = {
                    "total_usd_value": day_data.get("total_usd_value", 0),
                    "usdc_balance": day_data.get("usdc_balance", 0),
                    "usdt_balance": day_data.get("usdt_balance", 0),
                    "eth_balance": day_data.get("eth_balance", 0),
                    "usdc_daily_increase": day_data.get("usdc_daily_increase", 0),
                    "usdt_daily_increase": day_data.get("usdt_daily_increase", 0),
                    "eth_daily_increase": day_data.get("eth_daily_increase", 0)
                }
                
                self._update_csv("butterswap", csv_data)
                print(f"[ButterSwap] ✓ Updated CSV: Total=${csv_data['total_usd_value']:,.2f}")
                return csv_data
            else:
                print("[ButterSwap] ✗ No summary data available")
                return {}
        except Exception as e:
            print(f"[ButterSwap] ✗ Error: {e}")
            traceback.print_exc()
            return {}
    
    def run_chainflip_tracker(self) -> Dict[str, Any]:
        """Run Chainflip tracker and return daily data."""
        print("\n[Chainflip] Fetching balance data...")
        try:
            tracker = self.trackers["chainflip"]
            data = tracker.fetch_balances()
            tracker.store_balances(data)
            
            # Get today's summary
            summary = tracker.get_daily_summary(days=1)
            if summary:
                day_data = summary[0]
                csv_data = {
                    "total_usd_value": day_data.get("total_usd_value", 0),
                    "flip_balance": day_data.get("flip_balance", 0),
                    "usdc_balance": day_data.get("usdc_balance", 0),
                    "usdt_balance": day_data.get("usdt_balance", 0),
                    "eth_balance": day_data.get("eth_balance", 0),
                    "btc_balance": day_data.get("btc_balance", 0),
                    "flip_daily_increase": day_data.get("flip_daily_increase", 0),
                    "usdc_daily_increase": day_data.get("usdc_daily_increase", 0),
                    "usdt_daily_increase": day_data.get("usdt_daily_increase", 0),
                    "eth_daily_increase": day_data.get("eth_daily_increase", 0),
                    "btc_daily_increase": day_data.get("btc_daily_increase", 0)
                }
                
                self._update_csv("chainflip", csv_data)
                print(f"[Chainflip] ✓ Updated CSV: Total=${csv_data['total_usd_value']:,.2f}")
                return csv_data
            else:
                print("[Chainflip] ✗ No summary data available")
                return {}
        except Exception as e:
            print(f"[Chainflip] ✗ Error: {e}")
            traceback.print_exc()
            return {}
    
    def run_cowswap_tracker(self) -> Dict[str, Any]:
        """
        Run CowSwap Dune tracker and return daily data.
        
        PROCESS:
        1. Fetch volume and fees data from Dune Analytics query
        2. Store individual records in database
        3. Aggregate totals: sum all volume and fees from records
        4. Store daily totals in CSV
        
        FEE/VOLUME CAPTURE:
        - Dune query provides both volume AND fees directly
        - No fallback calculation needed (both metrics available)
        - If fees were missing, could use: fees = volume * 0.0055, but not needed here
        """
        print("\n[CowSwap] Fetching volume/fees data from Dune...")
        try:
            tracker = self.trackers["cowswap"]
            data = tracker.fetch_cowswap_data(limit=1000)
            
            if data:
                # Store data (individual records stored in SQLite)
                tracker.store_cowswap_data(data)
                
                # Calculate daily totals by aggregating all records
                # This sums up volume and fees from all transactions/records
                total_volume = 0.0
                total_fees = 0.0
                
                for record in data:
                    # Try different field names for volume and fees (case-insensitive)
                    volume = record.get("volume", record.get("Volume", 
                              record.get("volume_usd", record.get("total_volume", 0))))
                    fees = record.get("fees", record.get("Fees", 
                            record.get("fees_usd", record.get("total_fees", 0))))
                    
                    try:
                        total_volume += float(volume) if volume else 0.0
                    except (ValueError, TypeError):
                        pass
                    
                    try:
                        total_fees += float(fees) if fees else 0.0
                    except (ValueError, TypeError):
                        pass
                
                # Store aggregated totals in CSV for daily tracking
                csv_data = {
                    "volume": total_volume,
                    "fees": total_fees,
                    "record_count": len(data)  # Number of transactions/records aggregated
                }
                
                self._update_csv("cowswap", csv_data)
                print(f"[CowSwap] ✓ Updated CSV: Volume=${csv_data['volume']:,.2f}, "
                      f"Fees=${csv_data['fees']:,.2f}, Records={csv_data['record_count']}")
                return csv_data
            else:
                print("[CowSwap] ✗ Failed to fetch data")
                return {}
        except Exception as e:
            print(f"[CowSwap] ✗ Error: {e}")
            traceback.print_exc()
            return {}
    
    def run_portals_tracker(self) -> Dict[str, Any]:
        """
        Run Portals volume tracker and return daily data.
        
        PROCESS:
        1. Fetch volume data from Portals API for ShapeShift FOX tokens
        2. Aggregate volume across all networks (Ethereum, Arbitrum, Optimism, etc.)
        3. Store volume snapshots in database
        4. Calculate fees using: fees = volume * 0.0055 (55 bps)
        
        FEE CALCULATION:
        - Portals API provides volume but not direct fee data
        - Fees calculated from volume: fees_1d = total_volume_1d * 0.0055
        - Same approach as 0x tracker (volume-based fee estimation)
        """
        print("\n[Portals] Fetching volume data...")
        try:
            tracker = self.trackers["portals"]
            volume_data = tracker.fetch_volume()
            
            if volume_data:
                # Record snapshot (stores in database for historical tracking)
                tracker.record_snapshot(volume_data)
                
                # Prepare CSV data with volume metrics
                # NOTE: To get fees, multiply volume by 0.0055 (55 bps)
                # Example: fees_1d = total_volume_1d * 0.0055
                csv_data = {
                    "total_volume_1d": volume_data.get("total_volume_1d", 0),
                    "total_volume_7d": volume_data.get("total_volume_7d", 0),
                    "network_count": len(volume_data.get("network_breakdown", {}))  # Number of networks tracked
                }
                
                self._update_csv("portals", csv_data)
                print(f"[Portals] ✓ Updated CSV: 1d=${csv_data['total_volume_1d']:,.2f}, "
                      f"7d=${csv_data['total_volume_7d']:,.2f}")
                return csv_data
            else:
                print("[Portals] ✗ Failed to fetch volume data")
                return {}
        except Exception as e:
            print(f"[Portals] ✗ Error: {e}")
            traceback.print_exc()
            return {}
    
    def run_relay_tracker(self) -> Dict[str, Any]:
        """Run Relay tracker and return daily data."""
        print("\n[Relay] Fetching balance data...")
        try:
            tracker = self.trackers["relay"]
            data = tracker.fetch_balances()
            tracker.store_balances(data)
            
            # Get today's summary
            summary = tracker.get_daily_summary(days=1)
            if summary:
                day_data = summary[0]
                csv_data = {
                    "total_usd_value": day_data.get("total_usd_value", 0),
                    "eth_balance": day_data.get("eth_balance", 0),
                    "usdc_balance": day_data.get("usdc_balance", 0),
                    "usdt_balance": day_data.get("usdt_balance", 0),
                    "wbtc_balance": day_data.get("wbtc_balance", 0),
                    "eth_daily_increase": day_data.get("eth_daily_increase", 0),
                    "usdc_daily_increase": day_data.get("usdc_daily_increase", 0),
                    "usdt_daily_increase": day_data.get("usdt_daily_increase", 0),
                    "wbtc_daily_increase": day_data.get("wbtc_daily_increase", 0)
                }
                
                self._update_csv("relay", csv_data)
                print(f"[Relay] ✓ Updated CSV: Total=${csv_data['total_usd_value']:,.2f}")
                return csv_data
            else:
                print("[Relay] ✗ No summary data available")
                return {}
        except Exception as e:
            print(f"[Relay] ✗ Error: {e}")
            traceback.print_exc()
            return {}
    
    def run_all(self) -> Dict[str, Dict[str, Any]]:
        """
        Run all trackers and update CSV files.
        
        Returns:
            Dictionary with results from each tracker
        """
        print("=" * 60)
        print("RFox Super Tracker - Running All Affiliate Trackers")
        print("=" * 60)
        print(f"Date: {date.today().isoformat()}")
        print(f"CSV Directory: {self.csv_dir}")
        print()
        
        results = {
            "0x": self.run_0x_tracker(),
            "butterswap": self.run_butterswap_tracker(),
            "chainflip": self.run_chainflip_tracker(),
            "cowswap": self.run_cowswap_tracker(),
            "portals": self.run_portals_tracker(),
            "relay": self.run_relay_tracker()
        }
        
        print("\n" + "=" * 60)
        print("Summary")
        print("=" * 60)
        for tracker_name, data in results.items():
            if data:
                print(f"✓ {tracker_name}: Success")
            else:
                print(f"✗ {tracker_name}: Failed or no data")
        
        print(f"\nCSV files updated in: {self.csv_dir}")
        print("=" * 60)
        
        return results


def main():
    """Main entry point."""
    import argparse
    
    parser = argparse.ArgumentParser(description="RFox Super Tracker - Unified affiliate tracker")
    parser.add_argument(
        "--csv-dir",
        default="./csv_data",
        help="Directory to store CSV files (default: ./csv_data)"
    )
    parser.add_argument(
        "--tracker",
        choices=["0x", "butterswap", "chainflip", "cowswap", "portals", "relay", "all"],
        default="all",
        help="Which tracker to run (default: all)"
    )
    
    args = parser.parse_args()
    
    super_tracker = RFoxSuperTracker(csv_dir=args.csv_dir)
    
    if args.tracker == "all":
        super_tracker.run_all()
    elif args.tracker == "0x":
        super_tracker.run_0x_tracker()
    elif args.tracker == "butterswap":
        super_tracker.run_butterswap_tracker()
    elif args.tracker == "chainflip":
        super_tracker.run_chainflip_tracker()
    elif args.tracker == "cowswap":
        super_tracker.run_cowswap_tracker()
    elif args.tracker == "portals":
        super_tracker.run_portals_tracker()
    elif args.tracker == "relay":
        super_tracker.run_relay_tracker()


if __name__ == "__main__":
    main()

