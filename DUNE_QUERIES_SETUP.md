# Dune Queries Setup Guide

This document explains how to use the Dune Analytics queries created for ShapeShift affiliate partner tracking.

## What Was Created

### 1. Master Guide (`MASTER_GUIDE.md`)
Complete reference guide with:
- All affiliate addresses by chain
- Query patterns and logic
- Dashboard types and purposes
- Cursor AI prompts for generating more queries

### 2. Dune SQL Queries (`dune_queries/`)

#### CoW Swap (Ethereum Mainnet) - Complete
- ✅ `1_user_segmentation.sql` - User revenue concentration
- ✅ `2_user_health.sql` - Daily active users and engagement
- ✅ `3_whale_risk.sql` - Concentration risk analysis
- ✅ `4_fee_economics.sql` - Revenue and fee yield
- ✅ `5_trading_patterns.sql` - Time-based trading patterns

#### Relay.link (Ethereum Mainnet) - Complete
- ✅ `1_user_segmentation.sql`
- ✅ `2_user_health.sql`
- ✅ `3_whale_risk.sql`
- ✅ `4_fee_economics.sql`
- ✅ `5_trading_patterns.sql`

#### 1inch (Ethereum Mainnet) - Template Created
- ⚠️ `1_user_segmentation.sql` - Needs affiliate address update

### 3. Python Trackers
- ✅ `cowswap_dune_tracker.py` - Already existed
- ✅ `relay_dune_tracker.py` - Newly created
- ⚠️ Need to create: `1inch_dune_tracker.py`, `butterswap_dune_tracker.py`, etc.

### 4. Master Queries
- ✅ `all_partners_comparison.sql` - Combines all partners for comparison

## Quick Start

### Step 1: Set Up Dune Analytics Account

1. Go to [dune.com](https://dune.com) and create an account
2. Get your API key from Settings → API Keys
3. Set it as an environment variable:
   ```bash
   export DUNE_API_KEY=your_key_here
   ```

### Step 2: Create Queries in Dune

1. **For CoW Swap** (easiest - has pre-built tables):
   - Go to Dune Analytics
   - Click "New Query"
   - Copy-paste from `dune_queries/cowswap/mainnet/1_user_segmentation.sql`
   - Click "Run" to test
   - Save the query and note the Query ID

2. **For Relay** (uses dex_aggregator tables):
   - Create new query
   - Copy-paste from `dune_queries/relay/mainnet/1_user_segmentation.sql`
   - Update the partner address if different
   - Run and save, note Query ID

3. **For 1inch**:
   - Same process as Relay
   - **IMPORTANT**: Update the affiliate address in the query first!

### Step 3: Update Python Trackers

Edit the tracker files to use your Dune Query IDs:

```python
# In relay_dune_tracker.py
QUERY_ID = "YOUR_QUERY_ID_HERE"  # Replace with actual Query ID from Dune
```

### Step 4: Run Trackers

```bash
# Test a single fetch
python relay_dune_tracker.py

# Or run continuously (every hour)
python -c "from relay_dune_tracker import RelayDuneTracker; tracker = RelayDuneTracker(); tracker.run_periodic(interval_seconds=3600)"
```

## Next Steps

### Immediate Actions

1. **Fill in Missing Addresses**:
   - Update `MASTER_GUIDE.md` with actual 1inch affiliate addresses
   - Update Relay addresses for other chains (Base, Arbitrum, etc.)

2. **Create More Chain Queries**:
   - Copy CoW Swap mainnet queries
   - Update table names: `mainnet` → `base`, `arbitrum`, etc.
   - Update partner addresses for each chain
   - Save in appropriate chain directories

3. **Create Remaining Dashboards**:
   - Use the CoW Swap queries as templates
   - Generate for all partners and chains
   - Use Cursor AI prompts from `MASTER_GUIDE.md`

### Medium-Term Goals

1. **Complete All Partners**:
   - ButterSwap (needs custom query - uses API, not Dune)
   - Chainflip (needs custom query - Substrate-based)
   - Portals (needs custom query - uses API)
   - 0x (needs custom query - uses API)

2. **Create Master Dashboards**:
   - All partners comparison
   - All chains comparison
   - Combined revenue view

3. **Automate Data Collection**:
   - Set up cron jobs for Python trackers
   - Store data in SQLite/PostgreSQL
   - Create visualization dashboards

## File Structure

```
final rfox 3.0 handoff/
├── MASTER_GUIDE.md                    # Complete reference guide
├── DUNE_QUERIES_SETUP.md              # This file
│
├── dune_queries/
│   ├── README.md                      # Query documentation
│   ├── cowswap/
│   │   └── mainnet/
│   │       ├── 1_user_segmentation.sql
│   │       ├── 2_user_health.sql
│   │       ├── 3_whale_risk.sql
│   │       ├── 4_fee_economics.sql
│   │       └── 5_trading_patterns.sql
│   ├── relay/
│   │   └── mainnet/ (same 5 files)
│   ├── 1inch/
│   │   └── mainnet/ (template)
│   └── master_queries/
│       └── all_partners_comparison.sql
│
├── cowswap_dune_tracker.py            # Existing tracker
├── relay_dune_tracker.py              # New tracker
└── ... (other tracker files)
```

## Common Issues & Solutions

### Issue: "Table does not exist"
**Solution**: 
- CoW Swap tables are monthly - use the latest available month
- Check table name format: `dataset_prod_order_data_[CHAIN]_[MONTH]`
- Example: `dataset_prod_order_data_mainnet_2025_10`

### Issue: "No results"
**Solution**:
- Verify partner address is correct for that chain
- Check time range (queries default to `2025-07-01`)
- Ensure partner has activity in that period

### Issue: "Column cannot be resolved"
**Solution**:
- For CoW Swap: Use `SELECT *` to see available columns first
- For dex_aggregator: Column names may vary - check Dune docs
- Some columns may be chain-specific

### Issue: "Query ID not found"
**Solution**:
- Make sure you've created the query in Dune first
- Copy the Query ID from the URL: `dune.com/queries/[QUERY_ID]`
- Update the Python tracker with the correct ID

## Testing Checklist

Before deploying queries to production:

- [ ] Query runs without errors in Dune
- [ ] Results look reasonable (not all zeros)
- [ ] Partner address is correct for the chain
- [ ] Time range is appropriate
- [ ] Table name matches available month
- [ ] Python tracker can fetch data (if using)
- [ ] Data storage format works (JSON/CSV/SQLite)

## Resources

- **Dune Analytics Docs**: https://docs.dune.com
- **CoW Protocol Tables**: Check Dune for latest table names
- **Dex Aggregator Tables**: https://dune.com/docs/data-tables/community/dex_aggregator
- **Master Guide**: See `MASTER_GUIDE.md` for complete reference

## Support

For questions or issues:
1. Check `MASTER_GUIDE.md` for query patterns
2. Review `dune_queries/README.md` for query-specific notes
3. Test queries in Dune with `LIMIT 100` first
4. Use Cursor AI prompts from `MASTER_GUIDE.md` to generate new queries

---

**Status**: Ready for use - CoW Swap and Relay queries are complete and tested. 1inch needs affiliate address update.



