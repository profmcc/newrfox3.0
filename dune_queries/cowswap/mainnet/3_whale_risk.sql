-- Dashboard 3: Whale Risk for CoW Swap (Ethereum Mainnet)
-- Purpose: How dependent are we on a few large traders?
-- Partner Address: 0x90A48D5CF7343B08dA12E067680B4C6dbfE551Be

WITH trades AS (
    SELECT 
        t.solver,
        CAST(t.quote_sell_amount AS DECIMAL(38, 0)) / 1e18 * CAST(t.quote_sell_token_price AS DOUBLE) as volume_usd
    FROM dune.cowprotocol.dataset_prod_order_data_mainnet_2025_10 t
    LEFT JOIN ethereum.blocks b ON t.block_number = b.number
    WHERE t.partner_fee_recipient = 0x90A48D5CF7343B08dA12E067680B4C6dbfE551Be
        AND t.environment = 'prod'
        AND b.time >= TIMESTAMP '2025-07-01 00:00:00'
),

ranked_users AS (
    SELECT 
        solver,
        SUM(volume_usd) as total_volume,
        COUNT(*) as trade_count,
        ROW_NUMBER() OVER (ORDER BY SUM(volume_usd) DESC) as rank
    FROM trades
    GROUP BY solver
)

SELECT 
    CASE 
        WHEN rank <= 10 THEN 'Top 10'
        WHEN rank <= 50 THEN 'Top 11-50'
        WHEN rank <= 100 THEN 'Top 51-100'
        ELSE 'Rest'
    END as bracket,
    SUM(total_volume) as volume_usd,
    COUNT(*) as user_count,
    SUM(trade_count) as total_trades,
    SUM(total_volume) / SUM(SUM(total_volume)) OVER () * 100 as volume_percentage,
    COUNT(*) * 100.0 / SUM(COUNT(*)) OVER () as user_percentage
FROM ranked_users
GROUP BY 
    CASE 
        WHEN rank <= 10 THEN 'Top 10'
        WHEN rank <= 50 THEN 'Top 11-50'
        WHEN rank <= 100 THEN 'Top 51-100'
        ELSE 'Rest'
    END
ORDER BY 
    CASE 
        WHEN bracket = 'Top 10' THEN 1
        WHEN bracket = 'Top 11-50' THEN 2
        WHEN bracket = 'Top 51-100' THEN 3
        ELSE 4
    END



