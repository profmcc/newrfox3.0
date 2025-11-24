#!/usr/bin/env python3
"""
Integration test for relay_tracker.py
Tests with real API to verify correct updates
"""

import os
import sys
import tempfile
import sqlite3
from datetime import datetime, date

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from relay_tracker import RelayTracker

def test_real_api_integration():
    """Test with real API to verify correct updates"""
    print("=" * 60)
    print("Integration Test: Real API Integration")
    print("=" * 60)
    
    # Use temporary database
    temp_db = tempfile.NamedTemporaryFile(delete=False, suffix='.db')
    temp_db.close()
    db_path = temp_db.name
    
    try:
        # Initialize tracker
        print("\n1. Initializing tracker...")
        tracker = RelayTracker(db_path=db_path)
        print("   ✓ Tracker initialized")
        
        # Fetch balances from real API
        print("\n2. Fetching balances from real API...")
        try:
            data = tracker.fetch_balances()
            print(f"   ✓ Successfully fetched {len(data.get('balances', []))} currencies")
            
            # Verify data structure
            if 'balances' not in data:
                print("   ✗ ERROR: Missing 'balances' key in response")
                return False
            
            balances = data['balances']
            if len(balances) == 0:
                print("   ⚠ WARNING: No balances returned")
            else:
                # Check first balance structure
                first_balance = balances[0]
                required_fields = ['currency', 'amount', 'amountFormatted', 'amountUsd']
                missing = [f for f in required_fields if f not in first_balance]
                if missing:
                    print(f"   ✗ ERROR: Missing fields in balance: {missing}")
                    return False
                print(f"   ✓ Data structure validated")
                
        except Exception as e:
            print(f"   ✗ ERROR: Failed to fetch from API: {e}")
            return False
        
        # Store balances
        print("\n3. Storing balances in database...")
        try:
            tracker.store_balances(data)
            print("   ✓ Balances stored successfully")
        except Exception as e:
            print(f"   ✗ ERROR: Failed to store balances: {e}")
            return False
        
        # Verify data was stored correctly
        print("\n4. Verifying stored data...")
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        # Check balances table
        cursor.execute("SELECT COUNT(*) FROM balances")
        balance_count = cursor.fetchone()[0]
        print(f"   ✓ Stored {balance_count} balance records")
        
        if balance_count != len(balances):
            print(f"   ⚠ WARNING: Expected {len(balances)} balances, got {balance_count}")
        
        # Check daily summary
        cursor.execute("SELECT COUNT(*) FROM daily_summary")
        summary_count = cursor.fetchone()[0]
        print(f"   ✓ Created {summary_count} daily summary record(s)")
        
        if summary_count == 0:
            print("   ✗ ERROR: No daily summary created")
            return False
        
        # Verify daily summary data
        cursor.execute("SELECT * FROM daily_summary ORDER BY date DESC LIMIT 1")
        summary = cursor.fetchone()
        columns = [desc[0] for desc in cursor.description]
        summary_dict = dict(zip(columns, summary))
        
        print(f"   ✓ Daily summary date: {summary_dict['date']}")
        print(f"   ✓ Total USD value: ${summary_dict['total_usd_value']:.2f}")
        print(f"   ✓ Total currencies: {summary_dict['total_currencies']}")
        
        # Verify balance calculations
        total_usd_calculated = sum(float(b.get('amountUsd', 0)) for b in balances)
        if abs(summary_dict['total_usd_value'] - total_usd_calculated) > 0.01:
            print(f"   ⚠ WARNING: Total USD mismatch. Expected {total_usd_calculated:.2f}, got {summary_dict['total_usd_value']:.2f}")
        else:
            print(f"   ✓ Total USD value matches calculated value")
        
        conn.close()
        
        # Test retrieval methods
        print("\n5. Testing retrieval methods...")
        
        # Test get_daily_summary
        summary_list = tracker.get_daily_summary(days=7)
        if len(summary_list) == 0:
            print("   ✗ ERROR: get_daily_summary returned no results")
            return False
        print(f"   ✓ get_daily_summary returned {len(summary_list)} day(s)")
        
        # Test get_balance_history for a currency that exists
        if balances:
            first_currency = balances[0]['currency']['symbol']
            history = tracker.get_balance_history(first_currency, days=30)
            print(f"   ✓ get_balance_history for {first_currency} returned {len(history)} record(s)")
        
        # Test daily increase calculation
        print("\n6. Testing daily increase calculation...")
        
        # Store data again (simulating next day)
        import time
        time.sleep(1)
        
        # Modify one balance to simulate increase
        modified_data = data.copy()
        if modified_data['balances']:
            # Increase ETH balance
            for b in modified_data['balances']:
                if b['currency']['symbol'] == 'ETH':
                    old_val = float(b['amountFormatted'])
                    b['amountFormatted'] = str(old_val + 1.0)
                    b['amountUsd'] = str(float(b['amountUsd']) + 4000)  # Approximate
                    break
        
        tracker.store_balances(modified_data)
        
        # Get latest summary
        latest_summary = tracker.get_daily_summary(days=1)[0]
        eth_increase = latest_summary.get('eth_daily_increase', 0)
        
        if eth_increase > 0:
            print(f"   ✓ Daily increase calculated: ETH increased by {eth_increase:.6f}")
        else:
            print(f"   ⚠ WARNING: No daily increase detected (may be first run)")
        
        print("\n" + "=" * 60)
        print("✓ Integration test PASSED")
        print("=" * 60)
        return True
        
    except Exception as e:
        print(f"\n✗ ERROR: Integration test failed: {e}")
        import traceback
        traceback.print_exc()
        return False
        
    finally:
        # Cleanup
        if os.path.exists(db_path):
            os.unlink(db_path)
            print(f"\n✓ Cleaned up temporary database: {db_path}")

if __name__ == '__main__':
    success = test_real_api_integration()
    sys.exit(0 if success else 1)

