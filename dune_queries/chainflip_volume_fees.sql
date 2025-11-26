-- Chainflip Volume and Fees Query for ShapeShift Broker
-- This query tracks daily volume and fees for Chainflip broker partner
-- Broker Address (SS58): cFMeDPtPHccVYdBSJKTtCYuy7rewFNpro3xZBKaCGbSS2xhRi
-- Note: Chainflip uses Substrate/Polkadot, so we track on-chain swap events

WITH chainflip_swaps AS (
    SELECT 
        DATE_TRUNC('day', block_time) AS date_,
        COUNT(*) AS tx_count,
        SUM(
            CASE 
                WHEN ingress_value_usd IS NOT NULL THEN ingress_value_usd
                WHEN egress_value_usd IS NOT NULL THEN egress_value_usd
                ELSE 0
            END
        ) AS daily_volume_usd
    FROM ethereum.logs
    WHERE contract_address = '0x0000000000000000000000000000000000000000'  -- Update with actual Chainflip contract
        -- Filter for Chainflip swap events
        AND topic0 = '0x...'  -- Update with actual event signature
        AND block_time >= CURRENT_DATE - INTERVAL '90' days
    GROUP BY 1
),

chainflip_fees AS (
    SELECT 
        DATE_TRUNC('day', block_time) AS date_,
        SUM(
            CASE 
                -- Chainflip fees are typically in USDC
                WHEN token_address = '0xa0b86991c6218b36c1d19d4a2e9eb0ce3606eb48' THEN amount_usd
                ELSE 0
            END
        ) AS daily_fees_earned_usd
    FROM ethereum.token_transfers
    WHERE to_address = '0x...'  -- Update with ShapeShift broker fee address
        AND block_time >= CURRENT_DATE - INTERVAL '90' days
    GROUP BY 1
)

SELECT 
    COALESCE(s.date_, f.date_) AS date_,
    COALESCE(s.tx_count, 0) AS tx_count,
    COALESCE(s.daily_volume_usd, 0) AS daily_volume_usd,
    COALESCE(f.daily_fees_earned_usd, 0) AS daily_fees_earned_usd
FROM chainflip_swaps s
FULL OUTER JOIN chainflip_fees f ON s.date_ = f.date_
ORDER BY date_ DESC

-- Note: Chainflip is a Substrate-based chain, so you may need to:
-- 1. Use Chainflip-specific Dune data sources if available
-- 2. Query Chainflip's GraphQL API and write to Dune community data
-- 3. Track via the reporting-service.chainflip.io GraphQL endpoint



