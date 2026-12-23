-- These are counts at the point of each action. Raw flags can overlap.
CREATE VIEW audit AS
WITH flags AS (
  SELECT r.*,r.city<>s.city AS alias,created_at::TIMESTAMP AS wall,
         ends_with(created_at,'Z') AS utc_stamp
  FROM raw r JOIN stores s USING(store_id)
)
SELECT count(*) AS input_rows,countif(alias) AS city_edits,countif(utc_stamp) AS utc_rows,
       countif(utc_stamp AND (hour(wall)<4)<>(hour(wall+interval '330 minutes')<4)) AS new_band,
       (SELECT count(*) FROM normal) AS events,
       (SELECT count(*) FROM normal WHERE is_test) AS tests,
       (SELECT count(*) FROM normal WHERE NOT is_test AND status='CANCELLED') AS cancelled,
       (SELECT count(*) FROM normal WHERE NOT is_test AND status='REFUNDED') AS credits,
       (SELECT count(*) FROM delivered) AS deliveries,
       (SELECT count(*) FROM ledger) AS since_launch
FROM flags;

-- Scale the control group's variable contribution to the entire city population.
-- One observation per assigned user. Fixed expenditure stays at observed capacity.
CREATE VIEW paid_scenario AS
WITH baseline AS (
 SELECT city,count(*) AS population,count(*) FILTER(arm='control') AS sample_n,
        avg(n) FILTER(arm='control') AS rate,
        avg(margin) FILTER(arm='control') AS paid_cm,
        stddev_samp(margin) FILTER(arm='control') AS sd
 FROM users GROUP BY city
), bills AS (
 SELECT city,sum(charge) AS bill FROM nights GROUP BY city
)
SELECT city, population*rate AS orders,population*paid_cm-bill AS cm,
       1.96*population*sd/sqrt(sample_n) AS half_width
FROM baseline JOIN bills USING(city);

CREATE VIEW economics AS
SELECT coalesce(city,'All') AS market,band,count(*) AS orders,avg(gmv) AS basket,
 avg(discount) AS promo,avg(delivery_fee) AS fee,avg(revenue) AS revenue,
 avg(rider) AS rider,avg(pack) AS pack,avg(fixed) AS store_cost,
 avg(cm) AS margin,sum(cm) AS total,avg(cm-0.22*refund) AS refund_case
FROM ledger GROUP BY GROUPING SETS ((city,band),(band));
