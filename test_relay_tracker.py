#!/usr/bin/env python3
"""
Comprehensive test suite for relay_tracker.py
Tests all functionality including error handling, edge cases, and data validation
"""

import unittest
import sqlite3
import json
import tempfile
import os
import datetime
from unittest.mock import Mock, patch, MagicMock
import sys

# Add the current directory to path to import relay_tracker
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from relay_tracker import RelayTracker

class TestRelayTracker(unittest.TestCase):
    """Test suite for RelayTracker class"""
    
    def setUp(self):
        """Set up test fixtures"""
        # Create temporary database for each test
        self.temp_db = tempfile.NamedTemporaryFile(delete=False, suffix='.db')
        self.temp_db.close()
        self.db_path = self.temp_db.name
        
        # Sample API response data
        self.sample_api_response = {
            "balances": [
                {
                    "currency": {
                        "symbol": "ETH",
                        "name": "Ethereum",
                        "chainId": 1,
                        "address": "0x0000000000000000000000000000000000000000",
                        "decimals": 18,
                        "metadata": {
                            "logoURI": "https://example.com/eth.png",
                            "verified": True
                        }
                    },
                    "amount": "3230000000000000000",
                    "amountFormatted": "3.23",
                    "amountUsd": "13291.06",
                    "minimumAmount": "0.001"
                },
                {
                    "currency": {
                        "symbol": "USDC",
                        "name": "USD Coin",
                        "chainId": 1,
                        "address": "0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48",
                        "decimals": 6,
                        "metadata": {
                            "logoURI": "https://example.com/usdc.png",
                            "verified": True
                        }
                    },
                    "amount": "11339290000",
                    "amountFormatted": "11339.29",
                    "amountUsd": "11338.54",
                    "minimumAmount": "1"
                }
            ]
        }
    
    def tearDown(self):
        """Clean up test fixtures"""
        if os.path.exists(self.db_path):
            os.unlink(self.db_path)
    
    def test_init_database_creates_tables(self):
        """Test that database initialization creates required tables"""
        tracker = RelayTracker(db_path=self.db_path)
        
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Check balances table exists
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='balances'")
        self.assertIsNotNone(cursor.fetchone())
        
        # Check daily_summary table exists
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='daily_summary'")
        self.assertIsNotNone(cursor.fetchone())
        
        # Check indexes exist
        cursor.execute("SELECT name FROM sqlite_master WHERE type='index' AND name='idx_timestamp'")
        self.assertIsNotNone(cursor.fetchone())
        
        conn.close()
    
    def test_fetch_balances_success(self):
        """Test successful API fetch"""
        tracker = RelayTracker(db_path=self.db_path)
        
        with patch('requests.get') as mock_get:
            mock_response = Mock()
            mock_response.json.return_value = self.sample_api_response
            mock_response.raise_for_status = Mock()
            mock_get.return_value = mock_response
            
            result = tracker.fetch_balances()
            
            self.assertIn('balances', result)
            self.assertEqual(len(result['balances']), 2)
            mock_get.assert_called_once_with(tracker.api_url, timeout=30)
    
    def test_fetch_balances_api_error(self):
        """Test API error handling"""
        tracker = RelayTracker(db_path=self.db_path)
        
        with patch('requests.get') as mock_get:
            mock_get.side_effect = Exception("Network error")
            
            with self.assertRaises(Exception):
                tracker.fetch_balances()
    
    def test_store_balances_valid_data(self):
        """Test storing valid balance data"""
        tracker = RelayTracker(db_path=self.db_path)
        
        tracker.store_balances(self.sample_api_response)
        
        # Verify data was stored
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM balances")
        count = cursor.fetchone()[0]
        self.assertEqual(count, 2)
        
        # Verify daily summary was created
        cursor.execute("SELECT COUNT(*) FROM daily_summary")
        summary_count = cursor.fetchone()[0]
        self.assertEqual(summary_count, 1)
        
        conn.close()
    
    def test_store_balances_empty_data(self):
        """Test handling of empty balance data"""
        tracker = RelayTracker(db_path=self.db_path)
        
        empty_data = {"balances": []}
        tracker.store_balances(empty_data)
        
        # Should not crash, but create daily summary with 0 values
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT total_usd_value FROM daily_summary")
        total = cursor.fetchone()[0]
        self.assertEqual(total, 0.0)
        conn.close()
    
    def test_store_balances_missing_balances_key(self):
        """Test handling of missing balances key"""
        tracker = RelayTracker(db_path=self.db_path)
        
        invalid_data = {}
        # Should raise ValueError with improved error handling
        with self.assertRaises(ValueError):
            tracker.store_balances(invalid_data)
    
    def test_get_daily_summary(self):
        """Test retrieving daily summary"""
        tracker = RelayTracker(db_path=self.db_path)
        
        # Store some data first
        tracker.store_balances(self.sample_api_response)
        
        # Get summary
        summary = tracker.get_daily_summary(days=7)
        
        self.assertIsInstance(summary, list)
        self.assertGreater(len(summary), 0)
        self.assertIn('date', summary[0])
        self.assertIn('total_usd_value', summary[0])
    
    def test_get_balance_history(self):
        """Test retrieving balance history"""
        tracker = RelayTracker(db_path=self.db_path)
        
        # Store some data first
        tracker.store_balances(self.sample_api_response)
        
        # Get history
        history = tracker.get_balance_history('ETH', days=30)
        
        self.assertIsInstance(history, list)
        if len(history) > 0:
            self.assertIn('timestamp', history[0])
            self.assertIn('amount_formatted', history[0])
    
    def test_get_balance_history_sql_injection_protection(self):
        """Test that SQL injection is prevented in get_balance_history"""
        tracker = RelayTracker(db_path=self.db_path)
        
        # Store some data first
        tracker.store_balances(self.sample_api_response)
        
        # Try SQL injection in currency_symbol - should be safely parameterized
        malicious_input = "ETH' OR '1'='1"
        history = tracker.get_balance_history(malicious_input, days=30)
        
        # Should return empty (no matching currency) or handle safely
        self.assertIsInstance(history, list)
        # Should not return all records due to SQL injection
        self.assertEqual(len(history), 0)
    
    def test_daily_increase_calculation(self):
        """Test daily increase calculation logic"""
        tracker = RelayTracker(db_path=self.db_path)
        
        # Store first day's data
        tracker.store_balances(self.sample_api_response)
        
        # Modify data for second day (increase)
        day2_data = self.sample_api_response.copy()
        day2_data['balances'][0]['amountFormatted'] = "4.23"  # Increased ETH
        day2_data['balances'][0]['amountUsd'] = "17420.00"
        
        # Wait a moment to ensure different timestamp
        import time
        time.sleep(1)
        
        # Store second day's data
        tracker.store_balances(day2_data)
        
        # Check daily summary
        summary = tracker.get_daily_summary(days=2)
        if len(summary) >= 2:
            # Latest day should have increase
            latest = summary[0]
            self.assertGreaterEqual(latest.get('eth_daily_increase', 0), 0)
    
    def test_run_daily_update_success(self):
        """Test successful daily update"""
        tracker = RelayTracker(db_path=self.db_path)
        
        with patch.object(tracker, 'fetch_balances') as mock_fetch, \
             patch.object(tracker, 'store_balances') as mock_store:
            mock_fetch.return_value = self.sample_api_response
            
            tracker.run_daily_update()
            
            mock_fetch.assert_called_once()
            mock_store.assert_called_once_with(self.sample_api_response)
    
    def test_run_daily_update_failure(self):
        """Test daily update failure handling"""
        tracker = RelayTracker(db_path=self.db_path)
        
        with patch.object(tracker, 'fetch_balances') as mock_fetch:
            mock_fetch.side_effect = Exception("API Error")
            
            with self.assertRaises(Exception):
                tracker.run_daily_update()
    
    def test_balance_lookup_efficiency(self):
        """Test that balance lookup works correctly"""
        tracker = RelayTracker(db_path=self.db_path)
        
        # Store data with multiple currencies
        tracker.store_balances(self.sample_api_response)
        
        # Verify balances are stored correctly
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT currency_symbol FROM balances")
        symbols = [row[0] for row in cursor.fetchall()]
        
        self.assertIn('ETH', symbols)
        self.assertIn('USDC', symbols)
        conn.close()
    
    def test_database_connection_error_handling(self):
        """Test handling of database connection errors"""
        # Use invalid database path
        invalid_path = "/invalid/path/that/does/not/exist/db.db"
        
        # Should handle error gracefully or raise appropriate exception
        try:
            tracker = RelayTracker(db_path=invalid_path)
            # If it doesn't raise, that's also acceptable if parent dir exists
        except Exception as e:
            # Should be a database-related error
            self.assertIsInstance(e, (sqlite3.Error, OSError))
    
    def test_missing_currency_fields(self):
        """Test handling of missing currency fields"""
        tracker = RelayTracker(db_path=self.db_path)
        
        invalid_data = {
            "balances": [
                {
                    "currency": {
                        "symbol": "ETH"
                        # Missing other required fields
                    },
                    "amount": "1000"
                    # Missing other required fields
                }
            ]
        }
        
        # Should skip invalid balance and log warning, not crash
        tracker.store_balances(invalid_data)
        
        # Verify no balances were stored (validation should skip invalid entry)
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM balances")
        count = cursor.fetchone()[0]
        conn.close()
        
        # Should be 0 because validation failed
        self.assertEqual(count, 0)
    
    def test_negative_days_parameter(self):
        """Test handling of negative days parameter"""
        tracker = RelayTracker(db_path=self.db_path)
        
        # Should raise ValueError with improved validation
        with self.assertRaises(ValueError):
            tracker.get_daily_summary(days=-1)
    
    def test_empty_currency_symbol(self):
        """Test handling of empty currency symbol"""
        tracker = RelayTracker(db_path=self.db_path)
        
        # Should raise ValueError with improved validation
        with self.assertRaises(ValueError):
            tracker.get_balance_history('', days=30)

if __name__ == '__main__':
    unittest.main()

