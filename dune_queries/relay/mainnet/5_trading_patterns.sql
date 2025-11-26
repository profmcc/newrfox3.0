-- Dashboard 5: Trading Patterns for Relay.link (Ethereum Mainnet)
-- Purpose: When do users trade and what are the patterns?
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
    EXTRACT(DOW FROM b.time) as day_of_week,
    CASE EXTRACT(DOW FROM b.time)
        WHEN 0 THEN 'Sunday'
        WHEN 1 THEN 'Monday'
        WHEN 2 THEN 'Tuesday'
        WHEN 3 THEN 'Wednesday'
        WHEN 4 THEN 'Thursday'
        WHEN 5 THEN 'Friday'
        WHEN 6 THEN 'Saturday'
    END as day_name,
    EXTRACT(HOUR FROM b.time) as hour_of_day,
    COUNT(*) as trade_count,
    SUM(t.volume_usd) as total_volume_usd,
    SUM(t.fee_usd) as total_fees_usd,
    AVG(t.volume_usd) as avg_trade_size_usd,
    COUNT(DISTINCT DATE(b.time)) as active_days
FROM trades t
LEFT JOIN ethereum.blocks b ON t.block_number = b.number
GROUP BY EXTRACT(DOW FROM b.time), EXTRACT(HOUR FROM b.time)
ORDER BY day_of_week, hour_of_day



