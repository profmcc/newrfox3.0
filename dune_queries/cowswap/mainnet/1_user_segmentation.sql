-- Dashboard 1: User Segmentation for CoW Swap (Ethereum Mainnet)
-- Purpose: Understand revenue concentration - who makes us money?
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
),

user_volumes AS (
    SELECT 
        solver,
        SUM(volume_usd) as total_volume,
        SUM(fee_usd) as total_fees,
        COUNT(*) as trade_count,
        CASE 
            WHEN SUM(volume_usd) < 5 THEN 'Tiny'
            WHEN SUM(volume_usd) < 50 THEN 'Small'
            WHEN SUM(volume_usd) < 500 THEN 'Medium'
            ELSE 'Large'
        END as segment
    FROM trades
    GROUP BY solver
)

SELECT 
    segment,
    COUNT(*) as user_count,
    SUM(total_volume) as total_volume_usd,
    SUM(total_fees) as total_fees_usd,
    AVG(total_volume) as avg_volume_per_user,
    AVG(total_fees) as avg_fees_per_user,
    SUM(trade_count) as total_trades
FROM user_volumes
GROUP BY segment
ORDER BY 
    CASE segment
        WHEN 'Large' THEN 1
        WHEN 'Medium' THEN 2
        WHEN 'Small' THEN 3
        WHEN 'Tiny' THEN 4
    END



