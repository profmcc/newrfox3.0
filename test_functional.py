#!/usr/bin/env python3
"""Functional test - runs actual tracker operations"""

from relay_tracker import RelayTracker
import tempfile
import os

def test_functional():
    """Test actual tracker functionality"""
    # Use temp database
    temp_db = tempfile.NamedTemporaryFile(delete=False, suffix='.db')
    temp_db.close()
    db_path = temp_db.name

    try:
        tracker = RelayTracker(db_path=db_path)
        print('✓ Tracker created')
        
        # Fetch from real API
        data = tracker.fetch_balances()
        print(f'✓ Fetched {len(data.get("balances", []))} currencies')
        
        # Store
        tracker.store_balances(data)
        print('✓ Stored balances')
        
        # Get summary
        summary = tracker.get_daily_summary(days=1)
        if summary:
            print(f'✓ Summary: ${summary[0]["total_usd_value"]:.2f} USD, {summary[0]["total_currencies"]} currencies')
        
        # Get history
        if data.get('balances'):
            symbol = data['balances'][0]['currency']['symbol']
            history = tracker.get_balance_history(symbol, days=30)
            print(f'✓ History for {symbol}: {len(history)} records')
        
        print('✓ ALL FUNCTIONAL TESTS PASSED')
        return True
    except Exception as e:
        print(f'✗ ERROR: {e}')
        import traceback
        traceback.print_exc()
        return False
    finally:
        if os.path.exists(db_path):
            os.unlink(db_path)

if __name__ == '__main__':
    success = test_functional()
    exit(0 if success else 1)



