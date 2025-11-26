-- ButterSwap Volume and Fees Query for ShapeShift Affiliate
-- This query tracks daily volume and fees for ButterSwap affiliate partner
-- Affiliate Address: 0x35339070f178dC4119732982C23F5a8d88D3f8a3
-- Affiliate ID: 26

WITH butter_swaps AS (
    SELECT 
        DATE_TRUNC('day', block_time) AS date_,
        COUNT(*) AS tx_count,
        SUM(amount_usd) AS daily_volume_usd
    FROM dex.trades
    WHERE project = 'butterswap'
        AND tx_from = '0x35339070f178dC4119732982C23F5a8d88D3f8a3'  -- ShapeShift affiliate address
        AND block_time >= CURRENT_DATE - INTERVAL '90' days
    GROUP BY 1
),

butter_fees AS (
    SELECT 
        DATE_TRUNC('day', block_time) AS date_,
        SUM(
            CASE 
                WHEN token_out_address = '0x33daba9618a75a7aff103e53afe530fbacf4a3dd' THEN amount_usd  -- USDT
                WHEN token_out_address = '0x9f722b2cb30093f766221fd0d37964949ed66918' THEN amount_usd  -- USDC
                ELSE 0
            END
        ) AS daily_fees_earned_usd
    FROM dex.trades
    WHERE project = 'butterswap'
        AND tx_from = '0x35339070f178dC4119732982C23F5a8d88D3f8a3'
        AND block_time >= CURRENT_DATE - INTERVAL '90' days
    GROUP BY 1
)

SELECT 
    COALESCE(s.date_, f.date_) AS date_,
    COALESCE(s.tx_count, 0) AS tx_count,
    COALESCE(s.daily_volume_usd, 0) AS daily_volume_usd,
    COALESCE(f.daily_fees_earned_usd, 0) AS daily_fees_earned_usd
FROM butter_swaps s
FULL OUTER JOIN butter_fees f ON s.date_ = f.date_
ORDER BY date_ DESC



