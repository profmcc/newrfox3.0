-- Dashboard 5: Trading Patterns for CoW Swap (Ethereum Mainnet)
-- Purpose: When do users trade and what are the patterns?
-- Partner Address: 0x90A48D5CF7343B08dA12E067680B4C6dbfE551Be

WITH trades AS (
    SELECT 
        t.block_number,
        CAST(t.quote_sell_amount AS DECIMAL(38, 0)) / 1e18 * CAST(t.quote_sell_token_price AS DOUBLE) as volume_usd,
        CAST(t.partner_fee AS DECIMAL(38, 0)) / 1e18 * CAST(t.protocol_fee_native_price AS DOUBLE) as fee_usd
    FROM dune.cowprotocol.dataset_prod_order_data_mainnet_2025_10 t
    LEFT JOIN ethereum.blocks b ON t.block_number = b.number
    WHERE t.partner_fee_recipient = 0x90A48D5CF7343B08dA12E067680B4C6dbfE551Be
        AND t.environment = 'prod'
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



