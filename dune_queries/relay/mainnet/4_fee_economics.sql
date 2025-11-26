-- Dashboard 4: Fee Economics for Relay.link (Ethereum Mainnet)
-- Purpose: What's our revenue and how much per trade?
-- Partner Address: 0x9c9aA90363630d4ab1D9dbF416cc3BBC8d3Ed502

WITH trades AS (
    SELECT 
        t.block_number,
        t.amount_usd as volume_usd,
        t.amount_usd * 0.0055 as fee_usd
    FROM dex_aggregator.trades t
    LEFT JOIN ethereum.blocks b ON t.block_number = b.number
    WHERE t.project = 'relay'
        AND t.taker = 0x9c9aA90363630d4ab1D9dbF416cc3BBC8d3Ed502
        AND b.time >= TIMESTAMP '2025-07-01 00:00:00'
)

SELECT 
    DATE(b.time) as date_,
    SUM(t.volume_usd) as daily_volume_usd,
    SUM(t.fee_usd) as daily_fees_usd,
    COUNT(*) as daily_trade_count,
    SUM(t.fee_usd) / NULLIF(SUM(t.volume_usd), 0) * 10000 as fee_in_basis_points,
    AVG(t.fee_usd) as avg_fee_per_trade_usd,
    AVG(t.volume_usd) as avg_volume_per_trade_usd
FROM trades t
LEFT JOIN ethereum.blocks b ON t.block_number = b.number
GROUP BY DATE(b.time)
ORDER BY date_ DESC



