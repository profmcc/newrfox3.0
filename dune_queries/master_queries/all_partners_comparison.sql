-- Master Query: Compare All Partners Across All Chains
-- Purpose: Aggregate view of volume and fees across all ShapeShift affiliate partners
-- This query unions data from CoW Swap, Relay, and 1inch

WITH cowswap_mainnet AS (
    SELECT 
        'CoW Swap' as partner,
        'Ethereum' as chain,
        DATE(b.time) as date_,
        COUNT(*) as tx_count,
        SUM(CAST(t.quote_sell_amount AS DECIMAL(38, 0)) / 1e18 * CAST(t.quote_sell_token_price AS DOUBLE)) as volume_usd,
        SUM(CAST(t.partner_fee AS DECIMAL(38, 0)) / 1e18 * CAST(t.protocol_fee_native_price AS DOUBLE)) as fees_usd
    FROM dune.cowprotocol.dataset_prod_order_data_mainnet_2025_10 t
    LEFT JOIN ethereum.blocks b ON t.block_number = b.number
    WHERE t.partner_fee_recipient = 0x90A48D5CF7343B08dA12E067680B4C6dbfE551Be
        AND t.environment = 'prod'
        AND b.time >= TIMESTAMP '2025-07-01 00:00:00'
    GROUP BY DATE(b.time)
),

relay_mainnet AS (
    SELECT 
        'Relay' as partner,
        'Ethereum' as chain,
        DATE(b.time) as date_,
        COUNT(*) as tx_count,
        SUM(t.amount_usd) as volume_usd,
        SUM(t.amount_usd * 0.0055) as fees_usd
    FROM dex_aggregator.trades t
    LEFT JOIN ethereum.blocks b ON t.block_number = b.number
    WHERE t.project = 'relay'
        AND t.taker = 0x9c9aA90363630d4ab1D9dbF416cc3BBC8d3Ed502
        AND b.time >= TIMESTAMP '2025-07-01 00:00:00'
    GROUP BY DATE(b.time)
),

oneinch_mainnet AS (
    SELECT 
        '1inch' as partner,
        'Ethereum' as chain,
        DATE(b.time) as date_,
        COUNT(*) as tx_count,
        SUM(t.amount_usd) as volume_usd,
        SUM(t.amount_usd * 0.0055) as fees_usd
    FROM dex_aggregator.trades t
    LEFT JOIN ethereum.blocks b ON t.block_number = b.number
    WHERE t.project = '1inch'
        AND t.taker = 0x0000000000000000000000000000000000000000  -- [UPDATE WITH ACTUAL 1INCH ADDRESS]
        AND b.time >= TIMESTAMP '2025-07-01 00:00:00'
    GROUP BY DATE(b.time)
)

SELECT 
    partner,
    chain,
    date_,
    SUM(tx_count) as total_trades,
    SUM(volume_usd) as total_volume_usd,
    SUM(fees_usd) as total_fees_usd,
    AVG(volume_usd) as avg_daily_volume_usd,
    AVG(fees_usd) as avg_daily_fees_usd
FROM (
    SELECT * FROM cowswap_mainnet
    UNION ALL
    SELECT * FROM relay_mainnet
    UNION ALL
    SELECT * FROM oneinch_mainnet
) combined
GROUP BY partner, chain, date_
ORDER BY date_ DESC, total_volume_usd DESC



