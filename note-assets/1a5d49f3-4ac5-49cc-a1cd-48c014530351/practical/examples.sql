-- Run in a NEW in-memory DuckDB connection.
-- Shared fixtures
CREATE OR REPLACE TEMP VIEW demo_employees AS
SELECT * FROM (VALUES
    (1, 'Alice',   'Sales', 5000, DATE '2026-10-01', TIMESTAMP '2026-10-01 09:00:00', 0.10),
    (2, 'Bob',     'Tech',  7000, DATE '2026-10-05', TIMESTAMP '2026-10-05 09:15:00', 0.15),
    (3, 'Charlie', 'Sales', 6000, DATE '2026-10-10', TIMESTAMP '2026-10-10 08:45:00', 0.12)
) t(id, name, dept, salary, hire_date, checkin_at, bonus_rate);

CREATE OR REPLACE TEMP VIEW demo_salary_history AS
SELECT * FROM (VALUES
    (1, DATE '2026-08-01', 4500), (1, DATE '2026-09-01', 4800), (1, DATE '2026-10-01', 5000),
    (2, DATE '2026-08-01', 6000), (2, DATE '2026-09-01', 6500), (2, DATE '2026-10-01', 7000),
    (3, DATE '2026-08-01', 5500), (3, DATE '2026-09-01', 5800), (3, DATE '2026-10-01', 6000)
) t(id, pay_month, salary);

CREATE OR REPLACE TEMP VIEW demo_events AS
SELECT * FROM (VALUES
    (101, 1, TIMESTAMP '2026-10-01 08:00:00',  100),
    (102, 1, TIMESTAMP '2026-10-01 08:20:00',  200),
    (103, 1, TIMESTAMP '2026-10-01 09:00:00',  -50),
    (104, 1, TIMESTAMP '2026-10-01 10:20:00',  300),
    (105, 1, TIMESTAMP '2026-10-01 11:00:00', -100),
    (201, 2, TIMESTAMP '2026-10-05 09:15:00',  150),
    (301, 3, TIMESTAMP '2026-10-10 08:45:00',   80)
) t(event_id, id, event_at, change_amount);

CREATE OR REPLACE TEMP VIEW demo_dirty AS
SELECT * FROM (VALUES
    (1, ' Alice ', 'Sales', '5000', '01/10/2026 09:00:00', 'alice@example.com',   '00001'),
    (2, 'Bob',     'Tech',  '7000', '05/10/2026 09:15:00', 'bob@example.com',     '00002'),
    (3, 'Charlie', 'Sales', '6000', '10/10/2026 08:45:00', 'charlie@example.com', '00003'),
    (4, 'David',   'Tech',  'N/A',  'invalid',            NULL,                   '00004')
) t(id, raw_name, dept, raw_salary, raw_checkin, email, employee_code);

CREATE OR REPLACE TEMP VIEW demo_nested AS
SELECT e.id, e.name, e.dept, e.salary, n.salary_history, n.compensation,
       struct_pack(dept := e.dept, salary := e.salary) AS employee_info
FROM demo_employees e
JOIN (VALUES
    (1, [4500,5000],      MAP(['base','bonus'],[5000,500])),
    (2, [6000,6500,7000], MAP(['base','bonus'],[7000,1050])),
    (3, [6000],           MAP(['base'],[6000]))
) n(id, salary_history, compensation) USING (id);


-- A01 提取年、月、日、时、分、秒
SELECT name, checkin_at,
       year(checkin_at) AS y, month(checkin_at) AS m,
       day(checkin_at) AS d, hour(checkin_at) AS h,
       minute(checkin_at) AS mi, second(checkin_at) AS s
FROM demo_employees ORDER BY id;
-- 独立补充一个非零秒的模拟值，不改原始签到记录
WITH example AS (SELECT TIMESTAMP '2026-10-05 09:15:32' AS ts)
SELECT year(ts) AS y, month(ts) AS m, day(ts) AS d,
       hour(ts) AS h, minute(ts) AS mi, second(ts) AS s FROM example;


-- A02 通用日期成分提取
SELECT name, extract(year FROM checkin_at) AS y,
       date_part('month', checkin_at) AS m,
       extract(second FROM checkin_at) AS s
FROM demo_employees ORDER BY id;


-- A03 提取星期、季度及周数
SELECT name, dayofweek(hire_date) AS dow,
       isodow(hire_date) AS iso_dow, quarter(hire_date) AS q,
       week(hire_date) AS iso_week
FROM demo_employees ORDER BY id;


-- A04 获取当前日期与时间
SELECT current_date AS today, now() AS as_of,
       current_timestamp AS transaction_time;


-- A05 只保留日期或日内时间
SELECT name, checkin_at::DATE AS checkin_date,
       checkin_at::TIME AS checkin_time
FROM demo_employees ORDER BY id;


-- A06 日期时间格式化
SELECT name, strftime(checkin_at, '%Y-%m') AS report_month,
       strftime(checkin_at, '%H:%M:%S') AS clock_text
FROM demo_employees ORDER BY id;


-- A07 将文本解析为日期时间
SELECT id, raw_checkin,
       try_strptime(raw_checkin, '%d/%m/%Y %H:%M:%S') AS parsed_at
FROM demo_dirty ORDER BY id;
-- 严格解析的单条正常示例
SELECT strptime('05/10/2026 09:15:00', '%d/%m/%Y %H:%M:%S');


-- A08 截断日期时间以形成统计周期
SELECT date_trunc('month', checkin_at) AS month_start,
       count(*) AS employees
FROM demo_employees GROUP BY 1 ORDER BY 1;
SELECT name, date_trunc('hour', checkin_at) AS hour_start
FROM demo_employees ORDER BY id;


-- A09 获取月初、月末
SELECT name, date_trunc('month', hire_date)::DATE AS month_start,
       last_day(hire_date) AS month_end
FROM demo_employees ORDER BY id;


-- A10 日期时间加减
SELECT name, hire_date,
       date_add(hire_date, INTERVAL '3 months') AS probation_end,
       hire_date - INTERVAL '7 days' AS precheck_at
FROM demo_employees ORDER BY id;


-- A11 计算日期差：边界次数与完整单位
SELECT date_diff('month', DATE '2026-10-31', DATE '2026-11-01') AS boundary_count,
       date_sub('month', DATE '2026-10-31', DATE '2026-11-01') AS complete_months,
       age(DATE '2027-01-01', DATE '2026-10-01') AS tenure;


-- A12 计算实际经过的秒、分、小时
WITH pair AS (
  SELECT TIMESTAMP '2026-10-05 09:15:00' AS start_at,
         TIMESTAMP '2026-10-05 10:45:30' AS end_at
)
SELECT end_at-start_at AS elapsed,
       epoch(end_at-start_at) AS seconds,
       epoch(end_at-start_at)/60 AS minutes,
       epoch(end_at-start_at)/3600 AS hours
FROM pair;


-- A13 Unix 时间戳转换
SELECT name, epoch(checkin_at) AS unix_seconds,
       epoch_ms(checkin_at) AS unix_milliseconds,
       to_timestamp(epoch_ms(checkin_at)/1000.0) AT TIME ZONE 'UTC' AS utc_clock
FROM demo_employees ORDER BY id;


-- A14 时区转换
SELECT name, checkin_at,
       (checkin_at AT TIME ZONE 'Asia/Shanghai') AT TIME ZONE 'UTC' AS utc_at,
       timezone('UTC', checkin_at AT TIME ZONE 'Asia/Shanghai') AS utc_again
FROM demo_employees ORDER BY id;


-- A15 按固定时间区间分桶
SELECT event_id, event_at,
       time_bucket(INTERVAL '15 minutes', event_at,
                   TIMESTAMP '2026-10-01 00:00:00') AS bucket_start
FROM demo_events WHERE id=1 ORDER BY event_at;


-- A16 动态时间范围筛选
WITH params AS (SELECT TIMESTAMP '2026-10-01 11:00:00' AS as_of)
SELECT event_id, event_at FROM demo_events, params
WHERE event_at >= as_of - INTERVAL '2 hours' AND event_at < as_of
ORDER BY event_at;
-- 实时场景（假设事件时间存储为 UTC 的无时区时间戳）
SELECT * FROM demo_events
WHERE event_at >= (now() AT TIME ZONE 'UTC') - INTERVAL '24 hours'
  AND event_at < (now() AT TIME ZONE 'UTC');


-- A17 生成连续日期并补齐缺失周期
WITH days AS (
  SELECT d::DATE AS day FROM generate_series(DATE '2026-10-01', DATE '2026-10-05', INTERVAL '1 day') t(d)
), daily AS (
  SELECT hire_date AS day, count(*) AS n FROM demo_employees GROUP BY 1
)
SELECT days.day, coalesce(n,0) AS hires
FROM days LEFT JOIN daily USING (day) ORDER BY day;


-- A18 ISO 周归属及跨年处理
SELECT d, year(d) AS calendar_year, isoyear(d) AS iso_year,
       week(d) AS iso_week, yearweek(d) AS iso_yearweek
FROM (VALUES (DATE '2027-01-01'), (DATE '2027-01-04')) t(d);


-- B01 从左侧提取字符
SELECT name, left(name, 2) AS prefix FROM demo_employees ORDER BY id;


-- B02 从右侧提取字符
SELECT id, right(employee_code, 2) AS suffix FROM demo_dirty ORDER BY id;


-- B03 按位置截取文本
SELECT id, substring(employee_code, 4, 2) AS suffix FROM demo_dirty ORDER BY id;


-- B04 计算字符串长度
SELECT name, length(name) AS n FROM demo_employees ORDER BY id;


-- B05 清除首尾空格
SELECT raw_name, trim(raw_name) AS clean_name, ltrim(raw_name) AS left_clean, rtrim(raw_name) AS right_clean FROM demo_dirty WHERE id=1;


-- B06 统一大小写
SELECT name, lower(name) AS lowercase, upper(name) AS uppercase FROM demo_employees ORDER BY id;


-- B07 替换指定文本
SELECT name, replace(dept, 'Sales', '销售部') AS dept_label FROM demo_employees ORDER BY id;


-- B08 拼接多个字段
SELECT name, concat(name, ' (',dept,')') AS label, concat_ws('-',dept,name) AS key_text, name || ':' || dept AS detail FROM demo_employees ORDER BY id;


-- B09 按分隔符取出一段
SELECT id, split_part(email,'@',1) AS local_name, split_part(email,'@',2) AS domain FROM demo_dirty ORDER BY id;


-- B10 将字符串拆为列表
SELECT name, string_split(dept || ',' || name, ',') AS parts FROM demo_employees ORDER BY id;


-- B11 查找字符的位置
SELECT id, position('@' IN email) AS p1, strpos(email,'@') AS p2 FROM demo_dirty ORDER BY id;


-- B12 判断是否包含指定文本
SELECT name, contains(lower(name),'li') AS has_li FROM demo_employees ORDER BY id;


-- B13 判断文本开头或结尾
SELECT id, starts_with(employee_code,'000') AS prefix_ok, ends_with(email,'@example.com') AS domain_ok FROM demo_dirty ORDER BY id;


-- B14 补零及固定长度
SELECT id, lpad(id::VARCHAR,5,'0') AS employee_code, rpad(dept,8,' ') AS padded_dept FROM demo_employees ORDER BY id;


-- B15 正则匹配
SELECT id, regexp_matches(employee_code,'[0-9]+') AS contains_digits, regexp_full_match(employee_code,'[0-9]{5}') AS code_ok FROM demo_dirty ORDER BY id;


-- B16 正则提取
SELECT id, regexp_extract(email,'^([^@]+)@',1) AS local_name FROM demo_dirty ORDER BY id;


-- B17 正则替换
SELECT id, raw_name, regexp_replace(raw_name,'[[:space:]]+','','g') AS compact_name FROM demo_dirty ORDER BY id;


-- B18 模糊匹配与相似度
SELECT name, levenshtein(name,'Alic') AS edits, jaro_winkler_similarity(name,'Alic') AS similarity FROM demo_employees ORDER BY similarity DESC, id;


-- C01 四则运算
SELECT name, salary, salary+500 AS increased, salary-500 AS reduced, salary*bonus_rate AS bonus, salary/2 AS half_salary FROM demo_employees ORDER BY id;


-- C02 四舍五入与银行家舍入
SELECT round(2.5::DECIMAL(3,1),0) AS standard_round, round_even(2.5,0) AS even_round, round(3.14159,2) AS two_places;


-- C03 向上与向下取整
SELECT x, ceil(x) AS up, floor(x) AS down FROM (VALUES (2.7),(-2.7)) t(x);


-- C04 截断小数
SELECT x, trunc(x) AS truncated, floor(x) AS rounded_down FROM (VALUES (2.7),(-2.7)) t(x);


-- C05 绝对值
SELECT event_id, change_amount, abs(change_amount) AS magnitude FROM demo_events WHERE id=1 ORDER BY event_id;


-- C06 整数除法与取余
SELECT salary, salary // 3000 AS whole_units, salary % 3000 AS remainder FROM demo_employees ORDER BY id;


-- C07 判断数值正负
SELECT event_id, change_amount, sign(change_amount) AS direction FROM demo_events WHERE id=1 ORDER BY event_id;


-- C08 幂运算及平方根
SELECT name, power(salary-6000,2) AS squared_deviation, sqrt(power(salary-6000,2)) AS distance FROM demo_employees ORDER BY id;


-- C09 自然对数及常用对数
SELECT name, ln(salary) AS natural_log, log10(salary) AS base10_log FROM demo_employees ORDER BY id;


-- C10 同一行多个值的最大最小值
SELECT name, greatest(salary,6000) AS at_least_target, least(salary,6000) AS at_most_target FROM demo_employees ORDER BY id;


-- C11 随机数
SELECT id, name, random() AS random_score FROM demo_employees ORDER BY id;


-- C12 安全除法
SELECT name, salary, (salary-6000)/nullif(6000,0) AS change_rate, salary/nullif(0,0) AS undefined_rate FROM demo_employees ORDER BY id;


-- C13 检查无穷大与 NaN
SELECT x, isinf(x) AS infinite, isnan(x) AS not_a_number, isfinite(x) AS finite FROM (VALUES (1.0::DOUBLE), ('Infinity'::DOUBLE), ('NaN'::DOUBLE)) t(x);


-- D01 比较运算符
SELECT name, salary, salary=6000 AS equal_target, salary<>6000 AS not_equal, salary>=6000 AS qualified FROM demo_employees ORDER BY id;


-- D02 多条件逻辑组合
SELECT * FROM demo_employees WHERE (dept='Sales' AND salary>=6000) OR NOT (dept='Sales') ORDER BY id;


-- D03 区间筛选
SELECT name,salary FROM demo_employees WHERE salary BETWEEN 5000 AND 6000 ORDER BY id;


-- D04 集合匹配
SELECT name FROM demo_employees WHERE dept IN ('Sales','Tech') AND id NOT IN (2) ORDER BY id;


-- D05 通配符匹配
SELECT name FROM demo_employees WHERE name ILIKE 'a%' OR name LIKE 'Ch_rlie' ORDER BY id;


-- D06 缺失与非缺失判断
SELECT id, raw_salary, try_cast(raw_salary AS INTEGER) AS salary FROM demo_dirty WHERE try_cast(raw_salary AS INTEGER) IS NULL;


-- D07 支持 NULL 的等值比较
SELECT old_salary,new_salary, old_salary IS DISTINCT FROM new_salary AS changed FROM (VALUES (5000,5000),(NULL,7000),(NULL,NULL)) t(old_salary,new_salary);


-- D08 子查询存在性判断
SELECT e.name FROM demo_employees e WHERE EXISTS (SELECT 1 FROM demo_events v WHERE v.id=e.id AND v.change_amount<0) ORDER BY e.id;


-- D09 NULL 与三值逻辑
SELECT id, id NOT IN (2,NULL) AS not_in, NOT EXISTS (SELECT 1 FROM (VALUES (2),(NULL)) b(blocked_id) WHERE b.blocked_id=e.id) AS safe_exclusion FROM demo_employees e ORDER BY id;


-- D10 条件优先级与括号
SELECT name, dept='Sales' AND (salary>=6000 OR id=2) AS intended, dept='Sales' AND salary>=6000 OR id=2 AS unparenthesized FROM demo_employees ORDER BY id;


-- E01 去重计数
SELECT count(*) AS records, count(DISTINCT id) AS employees FROM demo_salary_history;


-- E02 加权平均
SELECT weighted_avg(bonus_rate,salary) AS weighted_rate, avg(bonus_rate) AS simple_rate FROM demo_employees;


-- E03 中位数
SELECT median(salary) AS median_salary, avg(salary) AS avg_salary FROM demo_employees;


-- E04 众数
SELECT mode(dept) AS most_common_dept FROM demo_employees;


-- E05 标准差与方差
SELECT stddev_pop(salary) AS pop_sd, stddev_samp(salary) AS sample_sd, var_pop(salary) AS pop_var, variance(salary) AS sample_var FROM demo_employees;


-- E06 分位数
SELECT quantile_cont(salary,[0.5,0.9,0.95,0.99]) AS continuous_q, quantile_disc(salary,0.9) AS discrete_p90 FROM demo_employees;


-- E07 近似去重计数
SELECT count(DISTINCT id) AS exact_n, approx_count_distinct(id) AS approx_n FROM demo_salary_history;


-- E08 近似分位数
SELECT quantile_cont(salary,0.9) AS exact_p90, approx_quantile(salary,0.9) AS approx_p90 FROM demo_salary_history;


-- E09 极值对应的记录
SELECT arg_max(name,salary) AS highest_paid, arg_min(name,salary) AS lowest_paid FROM demo_employees;


-- E10 合并组内文本
SELECT dept,string_agg(name,', ' ORDER BY name) AS employees FROM demo_employees GROUP BY dept ORDER BY dept;


-- E11 聚合为列表
SELECT id,list(salary ORDER BY pay_month) AS history FROM demo_salary_history GROUP BY id ORDER BY id;


-- E12 自动识别分组字段
SELECT dept,count(*) AS n,sum(salary) AS total_salary FROM demo_employees GROUP BY ALL ORDER BY dept;


-- E13 多种汇总口径
SELECT dept, grouping_id(dept) AS g, sum(salary) AS total FROM demo_employees GROUP BY GROUPING SETS ((dept),()) ORDER BY g,dept;


-- E14 分层小计与总计
SELECT dept,name,sum(salary) AS total,grouping_id(dept,name) AS g FROM demo_employees GROUP BY ROLLUP(dept,name) ORDER BY g,dept,name;


-- E15 多维交叉汇总
SELECT e.dept,h.pay_month,sum(h.salary) AS total,grouping_id(e.dept,h.pay_month) AS g FROM demo_salary_history h JOIN demo_employees e USING(id) GROUP BY CUBE(e.dept,h.pay_month) ORDER BY g,e.dept,h.pay_month;


-- E16 相关性与协方差
SELECT corr(salary,bonus_rate) AS r, covar_pop(salary,bonus_rate) AS covariance FROM demo_employees;


-- F01 连续排名
SELECT id,pay_month,salary,rank() OVER(ORDER BY salary DESC) AS r,dense_rank() OVER(ORDER BY salary DESC) AS dr FROM demo_salary_history ORDER BY salary DESC,id,pay_month;


-- F02 等量分组
SELECT name,salary,ntile(2) OVER(ORDER BY salary DESC,id) AS bucket FROM demo_employees ORDER BY bucket,salary DESC;


-- F03 百分比排名
SELECT name,salary,percent_rank() OVER(ORDER BY salary) AS pr FROM demo_employees ORDER BY salary;


-- F04 累积分布
SELECT name,salary,cume_dist() OVER(ORDER BY salary) AS cd FROM demo_employees ORDER BY salary;


-- F05 获取窗口首末值
SELECT id,pay_month,salary,
       first_value(salary) OVER w AS first_salary,
       last_value(salary) OVER w AS last_salary
FROM demo_salary_history
WINDOW w AS (PARTITION BY id ORDER BY pay_month
             ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING)
ORDER BY id,pay_month;


-- F06 累计求和
SELECT event_id,change_amount,
       sum(change_amount) OVER(PARTITION BY id ORDER BY event_at,event_id
          ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS cumulative_change
FROM demo_events WHERE id=1 ORDER BY event_at,event_id;


-- F07 计算组内及整体占比
SELECT name,dept,salary,
       salary/nullif(sum(salary) OVER(PARTITION BY dept),0) AS dept_share,
       salary/nullif(sum(salary) OVER(),0) AS all_share
FROM demo_employees ORDER BY id;


-- F08 移动平均
SELECT id,pay_month,salary,
       avg(salary) OVER(PARTITION BY id ORDER BY pay_month
          ROWS BETWEEN 1 PRECEDING AND CURRENT ROW) AS moving_avg
FROM demo_salary_history ORDER BY id,pay_month;


-- F09 按记录数量定义窗口
SELECT event_id,event_at,change_amount,
       sum(change_amount) OVER(ORDER BY event_at,event_id
         ROWS BETWEEN 2 PRECEDING AND CURRENT ROW) AS last_three_sum
FROM demo_events WHERE id=1 ORDER BY event_at,event_id;


-- F10 按时间范围定义窗口
SELECT event_id,event_at,change_amount,
       sum(change_amount) OVER(ORDER BY event_at
         RANGE BETWEEN INTERVAL '1 hour' PRECEDING AND CURRENT ROW) AS last_hour_sum
FROM demo_events WHERE id=1 ORDER BY event_at,event_id;


-- F11 相邻事件时间间隔
WITH prev AS (
  SELECT *,lag(event_at) OVER(PARTITION BY id ORDER BY event_at,event_id) AS previous_at
  FROM demo_events
)
SELECT event_id,id,event_at,previous_at,epoch(event_at-previous_at)/60 AS gap_minutes
FROM prev ORDER BY id,event_at,event_id;


-- F12 环比及增长率
WITH prev AS (
 SELECT *,lag(salary) OVER(PARTITION BY id ORDER BY pay_month) AS last_salary
 FROM demo_salary_history
)
SELECT id,pay_month,salary,last_salary,(salary-last_salary)/nullif(last_salary,0) AS growth_rate
FROM prev ORDER BY id,pay_month;


-- F13 重建累计余额
SELECT event_id,event_at,change_amount,
       1000 + sum(change_amount) OVER(ORDER BY event_at,event_id
         ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS balance
FROM demo_events WHERE id=1 ORDER BY event_at,event_id;


-- F14 识别连续行为与会话
WITH prev AS (
 SELECT *,lag(event_at) OVER(PARTITION BY id ORDER BY event_at,event_id) AS previous_at
 FROM demo_events
), boundaries AS (
 SELECT *,CASE WHEN previous_at IS NULL OR event_at-previous_at > INTERVAL '60 minutes'
               THEN 1 ELSE 0 END AS new_session
 FROM prev
)
SELECT id,event_id,event_at,new_session,
       sum(new_session) OVER(PARTITION BY id ORDER BY event_at,event_id
          ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS session_no
FROM boundaries ORDER BY id,event_at,event_id;


-- F15 获取每个员工的最新状态
SELECT id,pay_month,salary FROM demo_salary_history
QUALIFY row_number() OVER(PARTITION BY id ORDER BY pay_month DESC)=1
ORDER BY id;


-- G01 访问列表元素
SELECT name,list_extract(salary_history,1) AS first_salary,salary_history[-1] AS latest_salary FROM demo_nested ORDER BY id;


-- G02 计算列表长度
SELECT name,length(salary_history) AS records FROM demo_nested ORDER BY id;


-- G03 判断列表是否包含指定值
SELECT name,list_contains(salary_history,6000) AS contains_6000 FROM demo_nested ORDER BY id;


-- G04 列表去重与排序
SELECT name,list_sort(list_distinct(list_concat(salary_history,[salary]))) AS distinct_sorted FROM demo_nested ORDER BY id;


-- G05 列表内部聚合
SELECT name,list_sum(salary_history) AS total,list_avg(salary_history) AS average FROM demo_nested ORDER BY id;


-- G06 将列表展开为多行
SELECT name,unnest(salary_history) AS historical_salary FROM demo_nested ORDER BY id,historical_salary;


-- G07 提取结构体字段
SELECT name,struct_extract(employee_info,'dept') AS dept_extracted,employee_info.salary AS salary_extracted FROM demo_nested ORDER BY id;


-- G08 获取 MAP 的键和值
SELECT name,map_keys(compensation) AS keys_list,map_values(compensation) AS amounts,compensation['bonus'] AS bonus FROM demo_nested ORDER BY id;


-- G09 提取 JSON 字段
WITH docs AS (SELECT name,to_json(employee_info) AS j FROM demo_nested) SELECT name,json_extract(j,'$.salary') AS json_salary,json_extract_string(j,'$.dept') AS dept_text FROM docs ORDER BY name;


-- G10 检查 JSON 合法性
SELECT id,json_valid(raw_json) AS valid_json FROM (VALUES (1,'{"dept":"Sales"}'),(2,'{"dept":"Tech"}'),(3,'{"dept":"Sales"}'),(4,'invalid')) t(id,raw_json) ORDER BY id;


-- G11 探索 JSON 字段及类型
WITH docs AS (SELECT name,to_json(employee_info) AS j FROM demo_nested) SELECT name,json_keys(j) AS keys_list,json_type(j,'$.salary') AS salary_json_type FROM docs ORDER BY name;


-- G12 将 JSON 转为结构化字段
WITH docs AS (SELECT name,to_json(employee_info) AS j FROM demo_nested), typed AS (
 SELECT name,json_transform(j,'{"dept":"VARCHAR","salary":"INTEGER"}') AS info FROM docs
)
SELECT name,info.dept,info.salary FROM typed ORDER BY name;
SELECT from_json('{"dept":"Sales","salary":5000}'::JSON,'{"dept":"VARCHAR","salary":"INTEGER"}') AS info;


-- G13 展开 JSON 对象与数组
WITH docs AS (SELECT name,to_json(employee_info) AS j FROM demo_nested WHERE id=1)
SELECT name,p.key,p.value,p.type FROM docs, LATERAL json_each(j) p ORDER BY p.key;
WITH docs AS (SELECT to_json(employee_info) AS j FROM demo_nested WHERE id=1)
SELECT t.fullkey,t.type FROM docs,LATERAL json_tree(j) t ORDER BY t.id;


-- G14 列表内部筛选及转换
SELECT name,list_filter(salary_history,lambda x: x>=6000) AS qualifying,list_transform(salary_history,lambda x: x*2) AS doubled FROM demo_nested ORDER BY id;


-- H01 直接读取 Excel 文件
LOAD excel;
SELECT * FROM read_xlsx('fixtures/employees.xlsx',sheet='Employees');


-- H02 读取指定工作表
SELECT * FROM read_xlsx('fixtures/employees.xlsx',sheet='SalaryHistory') ORDER BY id,pay_month;


-- H03 读取指定单元格区域
SELECT * FROM read_xlsx('fixtures/employees.xlsx',sheet='Employees',range='A1:D3',header=true);


-- H04 控制字段类型推断
SELECT id,employee_code,typeof(employee_code) AS code_type
FROM read_csv('fixtures/employees_dirty.csv',header=true,types={'employee_code':'VARCHAR'});
SELECT * FROM read_xlsx('fixtures/employees.xlsx',sheet='Employees',all_varchar=true);


-- H05 批量读取多文件
SELECT * FROM read_csv('fixtures/salary_*.csv',header=true,union_by_name=true) ORDER BY id,pay_month;


-- H06 记录来源文件名
SELECT filename,count(*) AS n FROM read_csv('fixtures/salary_*.csv',header=true,filename=true) GROUP BY filename ORDER BY filename;


-- H07 直接读取 JSON 文件
SELECT id,name,dept,salary FROM read_json('fixtures/employees.json') ORDER BY id;


-- H08 导出 CSV 报表
COPY (SELECT id,name,dept,salary FROM demo_employees ORDER BY id)
TO 'output/employees.csv' (FORMAT CSV, HEADER true);
SELECT count(*) AS n FROM read_csv('output/employees.csv',header=true);


-- H09 导出 Excel 报表
COPY (SELECT id,name,dept,salary FROM demo_employees ORDER BY id)
TO 'output/employees.xlsx' (FORMAT XLSX, HEADER true);
SELECT count(*) AS n FROM read_xlsx('output/employees.xlsx', header=true);


-- H10 导出 Parquet
COPY (SELECT * FROM demo_salary_history ORDER BY id,pay_month)
TO 'output/salary_history.parquet' (FORMAT PARQUET);
SELECT count(*) AS n,sum(salary) AS total FROM read_parquet('output/salary_history.parquet');


-- H11 定位 CSV 导入异常
SELECT * FROM read_csv('fixtures/employees_bad.csv',header=true,
    columns={'id':'INTEGER','name':'VARCHAR','dept':'VARCHAR','salary':'INTEGER'},
    store_rejects=true,rejects_table='demo_reject_errors',rejects_scan='demo_reject_scans');
SELECT * FROM demo_reject_errors;


-- H12 检查外部数据结构及分布
DESCRIBE SELECT * FROM read_csv('fixtures/employees.csv',header=true);
SUMMARIZE SELECT * FROM read_csv('fixtures/employees.csv',header=true);


-- I01 新增数据
CREATE TEMP TABLE demo_mut_insert AS SELECT id,name,dept,salary FROM demo_employees;
INSERT INTO demo_mut_insert (id,name,dept,salary) VALUES (4,'David','Tech',NULL);
SELECT * FROM demo_mut_insert ORDER BY id;


-- I02 更新指定记录
CREATE TEMP TABLE demo_mut_update AS SELECT id,name,dept,salary FROM demo_employees;
SELECT * FROM demo_mut_update WHERE id=1;
UPDATE demo_mut_update SET salary=salary+500 WHERE id=1;
SELECT * FROM demo_mut_update ORDER BY id;


-- I03 删除指定记录
CREATE TEMP TABLE demo_mut_delete AS SELECT id,name,dept,salary FROM demo_employees;
SELECT * FROM demo_mut_delete WHERE id=2;
DELETE FROM demo_mut_delete WHERE id=2;
SELECT * FROM demo_mut_delete ORDER BY id;


-- I04 调整字段结构
CREATE TEMP TABLE demo_mut_alter AS SELECT id,name,dept,salary FROM demo_employees;
ALTER TABLE demo_mut_alter ADD COLUMN active BOOLEAN DEFAULT true;
DESCRIBE demo_mut_alter;
ALTER TABLE demo_mut_alter DROP COLUMN active;
DESCRIBE demo_mut_alter;


-- I05 处理唯一键冲突
CREATE TEMP TABLE demo_mut_upsert(id INTEGER PRIMARY KEY,name VARCHAR,dept VARCHAR,salary INTEGER);
INSERT INTO demo_mut_upsert SELECT id,name,dept,salary FROM demo_employees;
INSERT INTO demo_mut_upsert VALUES (1,'Alice','Sales',5200),(4,'David','Tech',NULL)
ON CONFLICT(id) DO UPDATE SET salary=excluded.salary;
SELECT * FROM demo_mut_upsert ORDER BY id;


-- I06 条件式合并更新
CREATE TEMP TABLE demo_mut_merge AS SELECT id,name,dept,salary FROM demo_employees;
MERGE INTO demo_mut_merge AS t
USING (VALUES (1,'Alice','Sales',5300),(4,'David','Tech',NULL)) AS s(id,name,dept,salary)
ON t.id=s.id
WHEN MATCHED THEN UPDATE SET salary=s.salary
WHEN NOT MATCHED THEN INSERT (id,name,dept,salary) VALUES(s.id,s.name,s.dept,s.salary);
SELECT * FROM demo_mut_merge ORDER BY id;


-- I07 追加历史快照
CREATE TEMP TABLE demo_mut_snapshot(id INTEGER,snapshot_date DATE,salary INTEGER,PRIMARY KEY(id,snapshot_date));
INSERT INTO demo_mut_snapshot SELECT id,DATE '2026-10-31',salary FROM demo_employees;
INSERT INTO demo_mut_snapshot SELECT id,DATE '2026-11-30',salary+500 FROM demo_employees;
SELECT id,snapshot_date,salary FROM demo_mut_snapshot ORDER BY id,snapshot_date;


-- I08 事务提交与回滚
CREATE TEMP TABLE demo_mut_tx AS SELECT id,name,dept,salary FROM demo_employees;
BEGIN TRANSACTION;
UPDATE demo_mut_tx SET salary=9999 WHERE id=1;
ROLLBACK;
SELECT salary AS rolled_back_salary FROM demo_mut_tx WHERE id=1;
BEGIN TRANSACTION;
UPDATE demo_mut_tx SET salary=5100 WHERE id=1;
COMMIT;
SELECT salary AS committed_salary FROM demo_mut_tx WHERE id=1;


-- I09 定义完整性约束
CREATE TEMP TABLE demo_mut_constraints (
  id INTEGER PRIMARY KEY,
  employee_code VARCHAR NOT NULL UNIQUE,
  name VARCHAR NOT NULL,
  salary INTEGER NOT NULL CHECK(salary>=0)
);
INSERT INTO demo_mut_constraints
SELECT id,lpad(id::VARCHAR,5,'0'),name,salary FROM demo_employees;
SELECT count(*) AS accepted FROM demo_mut_constraints;
-- 以下负例分别单独执行，预期报错；不要取消注释后一次批量运行：
-- INSERT INTO demo_mut_constraints VALUES (1,'00999','Duplicate',5000);
-- INSERT INTO demo_mut_constraints VALUES (4,'00004','David',-1);
-- INSERT INTO demo_mut_constraints VALUES (4,NULL,'David',5000);


-- I10 清空表和删除表
CREATE TEMP TABLE demo_mut_drop AS SELECT id,name,dept,salary FROM demo_employees;
TRUNCATE TABLE demo_mut_drop;
SELECT count(*) AS remaining FROM demo_mut_drop;
DROP TABLE demo_mut_drop;
