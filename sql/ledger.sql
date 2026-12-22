SET threads=4;
CREATE TABLE raw AS SELECT * FROM read_csv('data/orders.csv',
 types={'created_at':'VARCHAR','gmv':'DECIMAL(12,2)','discount':'DECIMAL(12,2)','delivery_fee':'DECIMAL(12,2)'});
CREATE TABLE stores AS FROM 'data/stores.csv';
CREATE TABLE arms AS FROM 'data/experiment_assignment.csv';
CREATE TABLE costs AS FROM 'data/cost_sheet.json';

-- Keep the local clock as a timestamp without a zone. City comes from the store key.
CREATE TABLE normal AS
 SELECT DISTINCT r.* EXCLUDE(city,created_at,source_system),s.city,s.night_enabled,
   CASE WHEN ends_with(created_at,'Z') THEN created_at::TIMESTAMP + INTERVAL '330 minutes'
        ELSE created_at::TIMESTAMP END AS ist
 FROM raw r JOIN stores s USING(store_id);
CREATE TABLE delivered AS FROM normal WHERE NOT is_test AND status='DELIVERED';
CREATE TABLE priced AS
 SELECT d.*, ist::DATE AS dt, hour(ist) AS hr,
   CASE WHEN hour(ist)<4 THEN 'Night' ELSE 'Day' END AS band,
   a.experiment_group AS arm, coalesce(f.refund,0) AS refund,
   delivered_minutes<=promised_minutes AS ontime,
   gross_margin_on_goods*(gmv-discount)+delivery_fee AS revenue,
   rider_cost_per_order AS rider, packaging_cost_per_order AS pack,
   revenue-rider-pack AS variable_cm
 FROM delivered d LEFT JOIN
   (SELECT regexp_replace(order_id,'-R$','') AS order_id,-gmv AS refund
    FROM normal WHERE status='REFUNDED' AND NOT is_test) f USING(order_id)
 LEFT JOIN arms a USING(customer_id)
 JOIN 'data/cost_rider_by_hour.csv' h ON h.hour=hour(d.ist)
 CROSS JOIN costs;
CREATE TABLE launched AS SELECT *, 1+((dt-DATE '2026-09-28')//7) AS wk FROM priced
 WHERE dt>=DATE '2026-09-28';

-- The full date spine retains the bill even on empty nights.
CREATE TABLE nights AS
 SELECT s.store_id,s.city,cal.d::date AS dt,
   night_store_cost_per_store_per_night_inr AS charge, count(l.order_id) AS orders
 FROM stores s CROSS JOIN generate_series(DATE '2026-09-28',DATE '2026-11-22',INTERVAL 1 DAY) cal(d)
 CROSS JOIN costs LEFT JOIN launched l ON l.store_id=s.store_id AND l.dt=cal.d AND l.band='Night'
 WHERE s.night_enabled GROUP BY ALL;
-- Charge occupied store-nights to their orders. Pool residual idle cost within store/week.
CREATE TABLE ledger AS
 WITH allocation AS (
  SELECT *, sum(if(orders=0,charge,0)) OVER w / nullif(sum(orders) OVER w,0) AS idle
  FROM nights WINDOW w AS (PARTITION BY store_id,date_trunc('week',dt))
 )
 SELECT l.*, if(band='Night',charge/orders+idle,0) AS fixed, variable_cm-fixed AS cm
 FROM launched l LEFT JOIN allocation a USING(store_id,dt);
-- One row per assigned customer, including those with no observed purchases.
CREATE TABLE users AS
 WITH prior AS (SELECT customer_id,count(*) AS before_n FROM priced
    WHERE dt<DATE '2026-09-28' GROUP BY 1)
 SELECT a.customer_id,c.city,a.experiment_group AS arm,coalesce(before_n,0) AS prior_orders,
    count(*) FILTER(band='Night') AS n,count(*) FILTER(band='Day') AS daytime,
    coalesce(sum(gmv) FILTER(band='Night'),0) AS basket,
    coalesce(sum(variable_cm) FILTER(band='Night'),0) AS margin,
    coalesce(sum(cm) FILTER(band='Night'),0) AS loaded,
    coalesce(sum(cm),0) AS all_cm
 FROM arms a JOIN 'data/customers.csv' c USING(customer_id)
 LEFT JOIN prior USING(customer_id) LEFT JOIN ledger l USING(customer_id) GROUP BY ALL;
