# ShapeShift Affiliate Analytics - Dune Queries

This directory contains Dune Analytics SQL queries for tracking volume and fees across all ShapeShift affiliate partners.

## Directory Structure

```
dune_queries/
├── cowswap/          # CoW Swap queries (uses pre-built Dune tables)
│   ├── mainnet/
│   │   ├── 1_user_segmentation.sql
│   │   ├── 2_user_health.sql
│   │   ├── 3_whale_risk.sql
│   │   ├── 4_fee_economics.sql
│   │   └── 5_trading_patterns.sql
│   ├── base/
│   ├── arbitrum/
│   └── ... (other chains)
│
├── relay/            # Relay.link queries (uses dex_aggregator tables)
│   └── mainnet/
│       └── (same 5 files)
│
├── 1inch/           # 1inch queries (uses dex_aggregator tables)
│   └── mainnet/
│       └── (same 5 files)
│
└── master_queries/   # Combined queries across all partners
```

## The 5 Dashboard Types

### 1. User Segmentation (`1_user_segmentation.sql`)
**Purpose**: Understand revenue concentration - who makes us money?

Groups users into segments (Tiny, Small, Medium, Large) based on trading volume and shows:
- User count per segment
- Total volume and fees per segment
- Average volume/fees per user

### 2. User Health (`2_user_health.sql`)
**Purpose**: Are we growing? Are users engaged?

Daily metrics showing:
- Daily active users (DAU)
- Total trades per day
- Average trade size
- Daily volume and fees

### 3. Whale Risk (`3_whale_risk.sql`)
**Purpose**: How dependent are we on a few large traders?

Shows concentration risk by grouping users into brackets:
- Top 10 users
- Top 11-50 users
- Top 51-100 users
- Rest

### 4. Fee Economics (`4_fee_economics.sql`)
**Purpose**: What's our revenue and how much per trade?

Daily revenue metrics:
- Daily volume and fees
- Fee yield in basis points
- Average fee per trade
- Average volume per trade

### 5. Trading Patterns (`5_trading_patterns.sql`)
**Purpose**: When do users trade and what are the patterns?

Heatmap data showing:
- Trade count by day of week and hour
- Volume and fees by time period
- Average trade size by time

## How to Use

### Step 1: Copy Query to Dune Analytics

1. Go to [dune.com](https://dune.com)
2. Create a new query
3. Copy-paste the SQL from one of the query files
4. Update the partner address if needed (see `MASTER_GUIDE.md` for addresses)
5. Update the table name for the correct month (e.g., `2025_10` → `2025_11`)

### Step 2: Run and Test

1. Click "Run" to test the query
2. Check for errors (see `MASTER_GUIDE.md` for common errors)
3. Verify results look correct

### Step 3: Create Dashboard

1. Create a new dashboard in Dune
2. Add the query as a visualization
3. Choose appropriate chart type:
   - User Segmentation: Table or Bar Chart
   - User Health: Time Series Line Chart
   - Whale Risk: Bar Chart or Pie Chart
   - Fee Economics: Time Series Line Chart
   - Trading Patterns: Heatmap

### Step 4: Use Python Tracker (Optional)

For automated data collection, use the Python tracker files:

```bash
# Set your Dune API key
export DUNE_API_KEY=your_key_here

# Run the tracker
python relay_dune_tracker.py
```

## Partner-Specific Notes

### CoW Swap
- Uses pre-built Dune tables: `dune.cowprotocol.dataset_prod_order_data_[CHAIN]_[MONTH]`
- Has direct `partner_fee_recipient` column
- Has `partner_fee` column for direct fee tracking
- Most accurate data source

### Relay.link
- Uses `dex_aggregator.trades` table
- Filter by `project = 'relay'`
- Filter by `taker` address (affiliate address)
- Fees estimated at 55 bps (0.0055) if not directly available

### 1inch
- Uses `dex_aggregator.trades` table
- Filter by `project = '1inch'`
- Filter by `taker` address (affiliate address)
- Fees estimated at 55 bps (0.0055) if not directly available

## Multi-Chain Support

To create queries for other chains:

1. Copy a mainnet query file
2. Update the table name:
   - CoW Swap: Change `mainnet` → `base`, `arbitrum`, etc.
   - Others: Change `ethereum.blocks` → `base.blocks`, `arbitrum.blocks`, etc.
3. Update the partner address for that chain (see `MASTER_GUIDE.md`)
4. Save in the appropriate chain directory

## Common Issues

### "Table does not exist"
- Check the month table exists (e.g., `2025_10`)
- CoW Swap tables are monthly - use the latest available month
- For other partners, ensure you're using the correct chain prefix

### "No results"
- Verify the partner address is correct for that chain
- Check the time range (queries default to `2025-07-01`)
- Ensure the partner has activity in that time period

### "Column cannot be resolved"
- For CoW Swap: Use `SELECT *` to see available columns
- For dex_aggregator: Column names may vary by chain

## Next Steps

1. Fill in missing partner addresses in `MASTER_GUIDE.md`
2. Create queries for all chains (Base, Arbitrum, Optimism, etc.)
3. Create master queries that combine all partners (see `master_queries/`)
4. Set up automated tracking with Python trackers
5. Build dashboards in Dune Analytics

## Reference

See `MASTER_GUIDE.md` in the project root for:
- Complete affiliate address list
- Chain information
- Query patterns and logic
- Cursor AI prompts for generating queries



