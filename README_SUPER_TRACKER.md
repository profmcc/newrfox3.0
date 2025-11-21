# RFox Super Tracker

Unified API that runs all 6 affiliate trackers and stores daily aggregated data in CSV files.

## Trackers Included

1. **0x Volume Tracker** - Tracks 0x relay volume (24h, 7d, 30d)
2. **ButterSwap Tracker** - Tracks ButterSwap affiliate balances and daily increases
3. **Chainflip Tracker** - Tracks Chainflip broker balances and daily increases
4. **CowSwap Dune Tracker** - Tracks CowSwap volume/fees from Dune API
5. **Portals Volume Tracker** - Tracks Portals volume (1d, 7d)
6. **Relay Tracker** - Tracks Relay.link balances and daily increases

## Usage

### Run All Trackers

```bash
cd "/Users/chrismccarthy/final rfox 3.0 handoff"
python3 rfox_super_tracker.py
```

### Run Specific Tracker

```bash
python3 rfox_super_tracker.py --tracker 0x
python3 rfox_super_tracker.py --tracker butterswap
python3 rfox_super_tracker.py --tracker chainflip
python3 rfox_super_tracker.py --tracker cowswap
python3 rfox_super_tracker.py --tracker portals
python3 rfox_super_tracker.py --tracker relay
```

### Custom CSV Directory

```bash
python3 rfox_super_tracker.py --csv-dir /path/to/csv/files
```

## CSV Output Files

The script creates/updates CSV files in `./csv_data/` (or custom directory):

- `0x_volume_daily.csv` - Daily 0x volume metrics
- `butterswap_balances_daily.csv` - Daily ButterSwap balances
- `chainflip_balances_daily.csv` - Daily Chainflip balances
- `cowswap_volume_daily.csv` - Daily CowSwap volume/fees
- `portals_volume_daily.csv` - Daily Portals volume
- `relay_balances_daily.csv` - Daily Relay balances

Each CSV file contains one row per day with all tracked metrics for that day. If run multiple times in the same day, it updates the existing row.

## CSV Columns

### 0x Volume
- `date`, `volume_24h`, `volume_7d`, `volume_30d`, `trade_count`

### ButterSwap
- `date`, `total_usd_value`, `usdc_balance`, `usdt_balance`, `eth_balance`, `usdc_daily_increase`, `usdt_daily_increase`, `eth_daily_increase`

### Chainflip
- `date`, `total_usd_value`, `flip_balance`, `usdc_balance`, `usdt_balance`, `eth_balance`, `btc_balance`, `flip_daily_increase`, `usdc_daily_increase`, `usdt_daily_increase`, `eth_daily_increase`, `btc_daily_increase`

### CowSwap
- `date`, `volume`, `fees`, `record_count`

### Portals
- `date`, `total_volume_1d`, `total_volume_7d`, `network_count`

### Relay
- `date`, `total_usd_value`, `eth_balance`, `usdc_balance`, `usdt_balance`, `wbtc_balance`, `eth_daily_increase`, `usdc_daily_increase`, `usdt_daily_increase`, `wbtc_daily_increase`

## Environment Variables

- `DUNE_API_KEY` - Required for CowSwap tracker (Dune API key)

## Cron Setup (Daily Run)

Add to crontab to run daily:

```bash
# Run all trackers daily at 1 AM
0 1 * * * cd "/Users/chrismccarthy/final rfox 3.0 handoff" && /usr/bin/python3 rfox_super_tracker.py >> /Users/chrismccarthy/rfox_super_tracker.log 2>&1
```

## Notes

- Each tracker maintains its own SQLite database for detailed history
- CSV files contain daily aggregated totals/values
- Running multiple times per day updates the same day's row
- All trackers run independently - if one fails, others continue

