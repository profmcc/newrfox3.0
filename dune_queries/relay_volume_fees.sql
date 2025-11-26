-- Relay.link Volume and Fees Query for ShapeShift Affiliate
-- This query tracks daily volume and fees for Relay.link affiliate partner
-- Affiliate Address: 0x9c9aA90363630d4ab1D9dbF416cc3BBC8d3Ed502

WITH relay_swaps AS (
    SELECT 
        DATE_TRUNC('day', block_time) AS date_,
        COUNT(*) AS tx_count,
        SUM(amount_usd) AS daily_volume_usd
    FROM dex.trades
    WHERE project = 'relay'
        AND tx_from = '0x9c9aA90363630d4ab1D9dbF416cc3BBC8d3Ed502'  -- ShapeShift affiliate address
        AND block_time >= CURRENT_DATE - INTERVAL '90' days
    GROUP BY 1
),

relay_fees AS (
    SELECT 
        DATE_TRUNC('day', block_time) AS date_,
        SUM(
            CASE 
                WHEN token_out_address IN (
                    '0xa0b86991c6218b36c1d19d4a2e9eb0ce3606eb48',  -- USDC (Ethereum)
                    '0xdac17f958d2ee523a2206206994597c13d831ec7',  -- USDT (Ethereum)
                    '0x82af49447d8a07e3bd95bd0d56f35241523fbab1'   -- WETH (Arbitrum)
                ) THEN amount_usd
                ELSE 0
            END
        ) AS daily_fees_earned_usd
    FROM dex.trades
    WHERE project = 'relay'
        AND tx_from = '0x9c9aA90363630d4ab1D9dbF416cc3BBC8d3Ed502'
        AND block_time >= CURRENT_DATE - INTERVAL '90' days
    GROUP BY 1
)

SELECT 
    COALESCE(s.date_, f.date_) AS date_,
    COALESCE(s.tx_count, 0) AS tx_count,
    COALESCE(s.daily_volume_usd, 0) AS daily_volume_usd,
    COALESCE(f.daily_fees_earned_usd, 0) AS daily_fees_earned_usd
FROM relay_swaps s
FULL OUTER JOIN relay_fees f ON s.date_ = f.date_
ORDER BY date_ DESC



