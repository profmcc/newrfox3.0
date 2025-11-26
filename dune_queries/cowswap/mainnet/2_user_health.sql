-- Dashboard 2: User Health for CoW Swap (Ethereum Mainnet)
-- Purpose: Are we growing? Are users engaged?
-- Partner Address: 0x90A48D5CF7343B08dA12E067680B4C6dbfE551Be

WITH trades AS (
    SELECT 
        t.solver,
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
    DATE(b.time) as date_,
    COUNT(DISTINCT t.solver) as daily_active_users,
    COUNT(*) as total_trades,
    SUM(t.volume_usd) as daily_volume_usd,
    SUM(t.fee_usd) as daily_fees_usd,
    AVG(t.volume_usd) as avg_trade_size_usd,
    AVG(t.fee_usd) as avg_fee_per_trade_usd
FROM trades t
LEFT JOIN ethereum.blocks b ON t.block_number = b.number
GROUP BY DATE(b.time)
ORDER BY date_ DESC



