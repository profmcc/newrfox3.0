-- Dashboard 4: Fee Economics for CoW Swap (Ethereum Mainnet)
-- Purpose: What's our revenue and how much per trade?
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



