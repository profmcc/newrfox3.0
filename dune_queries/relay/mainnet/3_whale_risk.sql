-- Dashboard 3: Whale Risk for Relay.link (Ethereum Mainnet)
-- Purpose: How dependent are we on a few large traders?
-- Partner Address: 0x9c9aA90363630d4ab1D9dbF416cc3BBC8d3Ed502

WITH trades AS (
    SELECT 
        t.taker as solver,
        t.amount_usd as volume_usd
    FROM dex_aggregator.trades t
    LEFT JOIN ethereum.blocks b ON t.block_number = b.number
    WHERE t.project = 'relay'
        AND t.taker = 0x9c9aA90363630d4ab1D9dbF416cc3BBC8d3Ed502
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



