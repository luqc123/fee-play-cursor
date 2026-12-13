# 数据来源与证据链接

生成说明：本仓库尽量使用交易所公开结算/交易参数；部分接口反爬或网络受限时，用期货公司公示交叉补齐并标注 `broker_proxy`。

## 交易所官网入口

| 交易所 | 官网 | 交易/结算参数 |
| --- | --- | --- |
| 中金所 CFFEX | https://www.cffex.com.cn/ | [交易参数](http://www.cffex.com.cn/cn/jycs.html) / [结算参数](http://www.cffex.com.cn/cn/jscs.html) |
| 郑商所 CZCE | https://www.czce.com.cn/ | 日结算参数 TXT，例如 https://www.czce.com.cn/cn/DFSStaticFiles/Future/2026/20261211/FutureDataClearParams.txt ；期权 https://www.czce.com.cn/cn/DFSStaticFiles/Option/2026/20261211/OptionDataClearParams.txt |
| 大商所 DCE | http://www.dce.com.cn/ | [日交易参数频道](http://www.dce.com.cn/dce/channel/list/180.html) |
| 上期所 SHFE | https://www.shfe.com.cn/ | [每日结算参数](https://www.shfe.com.cn/reports/tradedata/dailyandweeklydata/?query_params=js_f) |
| 广期所 GFEX | http://www.gfex.com.cn/ | [日交易参数](http://www.gfex.com.cn/gfex/rjycs/ywcs.shtml) / [日结算参数](http://www.gfex.com.cn/gfex/rjscs/ywcs.shtml) |

## 本仓库已落地的官方文件

- 中金所结算业务参数表：`data/cffex_20261123.csv`（含期货平今仓收取率、期权手续费）
- 郑商所近月期货结算参数：`data/raw/czce_futures_*.txt`、`data/czce_clear_*.txt`
- 郑商所期权结算参数：`data/raw/czce_options_*.txt`（体量大，默认 gitignore）
- 广期所日交易参数 API 样本：`data/raw/gfex_day_trade.json`

## 手续费交叉校验（期货公司公示）

- 长江期货：https://www.cjfco.com.cn/main/customerservice/tradingguide/gssxfbzgs/index.shtml
- 申万期货：https://appfz.sywgqh.com.cn/Pc/Aboutus/Public_Info/sxfgs

## 交返 / 申报费（结构化结论）

详见 `research/fee_rebate_flow_fees.md` 与 `research/fee_rules.json`（含官方证据分级）。要点：

- 官网科目名是**申报费**（上期所称信息量申报费），不是「流量费」
- 2025-01-07 起会员不得对认定的**高频交易者**做手续费减收
- 2024 年约 30%+10% 的减收是**会员层**媒体口径，且已剔除特定程序化客户，不能直接当客户返还率

核心证据入口：

- 中金所收费目录 / 梯度申报费 PDF：http://www.cffex.com.cn/u/cms/www/202606/01175123xpr3.pdf
- 中金所 2026 交割与行权减半：http://www.cffex.com.cn/cn/jystz/20251222/47020.html
- 上期所收费一览表：https://www.shfe.com.cn/reports/businessdata/feeandcharges/202501/t20250102_824218.html
- 上期所 2026 减免：https://www.shfe.com.cn/publicnotice/notice/202512/t20251222_829850.html
- 广期所 2026 减免：http://www.gfex.com.cn/gfex/tzts/202512/f95f7ab5bf5d450b96eb7eecb6720437.shtml
- 财新 2024 交返报道：https://finance.caixin.com/2024-01-08/102154365.html

## 前端数据

- `data/fees.json`：模拟交易使用的品种手续费/保证金摘要（约 127 条，含期货+期权系列）
- `research/fee_rules.json`：交返与申报费结构化规则


## 中金所补录

- 本地文件 data/cffex_20261123.csv（官网结算业务参数表 20261123）


## 中金所补录

- 本地文件 data/cffex_20261123.csv（官网结算业务参数表 20261123）
