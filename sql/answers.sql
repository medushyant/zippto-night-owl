-- 01 Delivered orders across 16 weeks
SELECT count(*) AS deliveries FROM delivered;
-- 02 Net GMV by city (INR)
SELECT city,sum(gmv-refund) AS net_gmv
FROM ledger GROUP BY city ORDER BY net_gmv DESC;
-- 03 Night share of orders (%)
SELECT round(100*avg((band='Night')::INT),4) AS pct FROM ledger;
-- 04 Average basket (INR)
SELECT band,round(avg(gmv),2) AS aov
FROM ledger GROUP BY band ORDER BY band;
-- 05 On-time delivery (%)
SELECT band,round(100*avg(ontime::INT),4) AS pct
FROM ledger GROUP BY band ORDER BY band;
-- 06 Contribution per order (INR)
SELECT band,round(avg(cm),2) AS margin
FROM ledger GROUP BY band ORDER BY band;
-- 07 Lowest night contribution per order (INR)
SELECT city,round(avg(cm),2) AS margin FROM ledger
WHERE band='Night' GROUP BY city ORDER BY avg(cm) LIMIT 1;
-- 08 Repeat share among night buyers (%)
SELECT round(100*avg((n>=2)::INT),4) AS pct FROM users WHERE n>0;
-- 09 Refunds as a share of GMV (%)
SELECT band,round(100*sum(refund)/sum(gmv),4) AS pct
FROM ledger GROUP BY band ORDER BY band;
-- 10 Duplicate event rows removed
SELECT count(*)-count(DISTINCT order_id) AS duplicates FROM raw;
-- 11 Raw UTC timestamps
SELECT count(*) AS utc_rows FROM raw WHERE ends_with(created_at,'Z');
-- 12 Night orders per assigned user and relative lift (%)
WITH rates AS (SELECT avg(n) FILTER(arm='free_delivery') AS f,
 avg(n) FILTER(arm='control') AS c FROM users)
SELECT round(f,6) AS free,round(c,6) AS control,
 round(100*(f/c-1),4) AS lift_pct FROM rates;
