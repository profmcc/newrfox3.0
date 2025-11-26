-- Dashboard 1: User Segmentation for Relay.link (Ethereum Mainnet)
-- Purpose: Understand revenue concentration - who makes us money?
-- Partner Address: 0x9c9aA90363630d4ab1D9dbF416cc3BBC8d3Ed502
-- Note: Relay uses dex_aggregator.trades table (no pre-built tables like CoW)

WITH trades AS (
    SELECT 
        t.taker as solver,
        t.block_number,
        t.amount_usd as volume_usd,
        -- Estimate fees: Relay typically uses ~55 bps (0.0055)
        t.amount_usd * 0.0055 as fee_usd
    FROM dex_aggregator.trades t
    LEFT JOIN ethereum.blocks b ON t.block_number = b.number
    WHERE t.project = 'relay'
        AND t.taker = 0x9c9aA90363630d4ab1D9dbF416cc3BBC8d3Ed502  -- ShapeShift affiliate address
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



