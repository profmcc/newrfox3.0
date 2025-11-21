# ButterSwap Tracker

A daily balance tracker for ButterSwap affiliate fees, similar to the Relay and Chainflip trackers.

## Location
- Script: `/Users/chrismccarthy/butterswap_tracker.py`
- Database: `/Users/chrismccarthy/butterswap_balances.db`
- Log: `/Users/chrismccarthy/butterswap_tracker.log`

## Affiliate Address
`0x35339070f178dC4119732982C23F5a8d88D3f8a3`

## Current Status
The script successfully:
- ✅ Connects to the ButterSwap API endpoint
- ✅ Fetches dashboard data with fees information
- ✅ Queries smart contract via RPC for USDT equivalent balance
- ✅ Stores data in SQLite database
- ✅ Tracks daily summaries with increases
- ✅ Currently tracking: **~$322.76 USDT** equivalent balance

## API Endpoints

### Dashboard API
**URL**: `https://butterapi.chainservice.io/api/forpm/dashboard?address=0x35339070f178dC4119732982C23F5a8d88D3f8a3`

**Method**: GET

### RPC Contract Call
**URL**: `https://rpc.maplabs.io/`

**Method**: POST (JSON-RPC)

**Contract**: `0x4De2ADb9cB88c10Bf200F76c18035cbB8906b6bC`

**Function**: `getTotalBalance(uint256 affiliateId, address[] tokens, address quoteToken)`

**Function Selector**: `0x47b2f8d9`

**Affiliate ID**: 26

**Quote Token**: USDT (`0x33daba9618a75a7aff103e53afe530fbacf4a3dd`)

The contract returns the total USDT equivalent balance with **18 decimals**, which is then divided by 10^18 to get the actual USDT amount.

## Authentication
The API may require a JWT Bearer token. The script currently works without authentication for the dashboard endpoint, but if you encounter 401 errors, you may need to:
1. Generate a JWT token with the affiliate address
2. Add token generation logic to the `get_auth_token()` method

## Usage
```bash
cd /Users/chrismccarthy
source relay_env/bin/activate
python3 butterswap_tracker.py
```

## Cron Setup
To run daily at midnight (similar to relay_tracker and chainflip_tracker):
```bash
0 0 * * * cd /Users/chrismccarthy && source relay_env/bin/activate && python3 butterswap_tracker.py >> butterswap_tracker.log 2>&1
```

## Notes
- The script tracks the `fees` field from the dashboard endpoint
- Currently fees are $0.00, but the script will track increases as they accumulate
- The script also logs total volume for reference

