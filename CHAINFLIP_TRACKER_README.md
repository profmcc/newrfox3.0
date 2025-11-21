# Chainflip Tracker

A daily balance tracker for Chainflip broker affiliate fees, similar to the Relay tracker.

## Location
- Script: `/Users/chrismccarthy/chainflip_tracker.py`
- Database: `/Users/chrismccarthy/chainflip_balances.db`
- Log: `/Users/chrismccarthy/chainflip_tracker.log`

## Broker Address
`cFMeDPtPHccVYdBSJKTtCYuy7rewFNpro3xZBKaCGbSS2xhRi`

## Current Status
The script successfully:
- ✅ Connects to the GraphQL endpoint (`cache-service.chainflip.io/graphql`)
- ✅ Fetches broker account information using `brokerAccountByIdSs58`
- ✅ Retrieves `earnedFeesUsdc` (accumulated fees in USDC)
- ✅ Stores data in SQLite database
- ✅ Tracks daily summaries with increases
- ✅ Currently tracking: **$2,358.70 USDC** in earned fees

## GraphQL Query
The script uses the following query to get broker balance data:
```graphql
query GetBrokerAccount($idSs58: String!) {
  accountByIdSs58(idSs58: $idSs58) {
    idSs58
    brokerAccountByIdSs58 {
      idSs58
      flipBalance
      earnedFeesUsdc  # This is the accumulated fees (in micro-units, 6 decimals)
      bondedFlipBalance
      withdrawalAddress
      alias
    }
  }
}
```

**Endpoint**: `https://cache-service.chainflip.io/graphql`

## Usage
```bash
cd /Users/chrismccarthy
python3 chainflip_tracker.py
```

## Cron Setup
To run daily at midnight (similar to relay_tracker):
```bash
0 0 * * * cd /Users/chrismccarthy && source relay_env/bin/activate && python3 chainflip_tracker.py >> chainflip_tracker.log 2>&1
```
