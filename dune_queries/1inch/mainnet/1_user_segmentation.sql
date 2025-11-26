-- Dashboard 1: User Segmentation for 1inch (Ethereum Mainnet)
-- Purpose: Understand revenue concentration - who makes us money?
-- Partner Address: [TO BE FILLED - research 1inch affiliate address]
-- Note: 1inch uses dex_aggregator.trades table

WITH trades AS (
    SELECT 
        t.taker as solver,
        t.block_number,
        t.amount_usd as volume_usd,
        -- Estimate fees: 1inch typically uses ~55 bps (0.0055)
        t.amount_usd * 0.0055 as fee_usd
    FROM dex_aggregator.trades t
    LEFT JOIN ethereum.blocks b ON t.block_number = b.number
    WHERE t.project = '1inch'
        AND t.taker = 0x0000000000000000000000000000000000000000  -- [UPDATE WITH ACTUAL 1INCH AFFILIATE ADDRESS]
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



