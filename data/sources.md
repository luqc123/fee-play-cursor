# 数据来源

整理日期：2026-12-13。窗口：2026-11-13 至 2026-12-11（约一个月的交易日）。

费率约定：`rate.value` 为成交金额比例（万分之 1 = 0.0001）；`fixed.value` 为元/手。保证金写成小数。

## 官方文件

- 中金所结算参数 CSV（最近成功日 20261127）：`http://www.cffex.com.cn/sj/jscs/YYYYMM/DD/YYYYMMDD_1.csv`。交易参数说明页：http://www.cffex.com.cn/cn/jycs.html 。结算参数栏目：http://www.cffex.com.cn/cn/jscs.html 。
- 成功下载的中金所交易日共 2 天。2026-12 的多数日期返回 404 页面（HTTP 仍是 200）。
- 郑商所期货结算参数（最近 20261211）：`http://www.czce.com.cn/cn/DFSStaticFiles/Future/2026/YYYYMMDD/FutureDataClearParams.txt`，成功 21 天。
- 郑商所期权结算参数：http://www.czce.com.cn/cn/DFSStaticFiles/Option/2026/20261211/OptionDataClearParams.txt
- 上期所期货结算参数（最近 20261211）：`https://www.shfe.com.cn/data/tradedata/future/dailydata/jsYYYYMMDD.dat`，成功 21 天。比例字段 /1000 = 成交金额比例。
- 上期所涨跌停与保证金：https://www.shfe.com.cn/data/busiparamdata/future/ContractDailyTradeArgument20261211.dat
- 上期所期权结算参数：https://www.shfe.com.cn/data/tradedata/option/dailydata/js20261211.dat
- 广期所日交易参数（保证金、涨跌停）：POST http://www.gfex.com.cn/u/interfacesWebTtQueryTradPara/loadDayList ，页面 http://www.gfex.com.cn/gfex/rjycs/ywcs.shtml 。响应时间 2026-12-13 09:44:53 UTC。
- 广期所 2026-12-10 公告（财联社转述，LC2712 / PS2712 手续费）：https://www.cls.cn/detail/2558616
- 广期所 2026-07-07 公告转载（更早的多晶硅、碳酸锂费率）：https://www.guoyuanqh.com/notice/details_616_30879.html

## 第三方交叉核对

- 宽源量化交易所标准手续费表，页面标注更新时间 2026-12-11：
  - CFFEX: https://www.quantcont.com/shouxufei/jiaoyisuo/CFFEX
  - CZCE: https://www.quantcont.com/shouxufei/jiaoyisuo/CZCE
  - DCE: https://www.quantcont.com/shouxufei/jiaoyisuo/DCE
  - SHFE: https://www.quantcont.com/shouxufei/jiaoyisuo/SHFE
  - GFEX: https://www.quantcont.com/shouxufei/jiaoyisuo/GFEX
- 用途：上期所平今（官方日文件没有平今字段）；大商所全部期货费率与保证金（官网 412）；广期所手续费（官方接口没有手续费）。开仓费和保证金已与中金所、郑商所、上期所官方文件对过。
- 中天期货 2026-11-26 / 2026-11-30 保证金与手续费公示（公司保证金高于交易所，只采用其中「交易所保证金」一列做核对，不用其手续费列）：https://www.iztqh.com/intro/26.html
- 大商所日内开仓与平今同标准的规则说明（中银国际期货，解释规则，不采用其中举例费率）：https://www.bocifco.com/newsinfo.aspx?id=42143
- 郑商所期权最小变动价位：https://www.founderfu.com/qiquanjiaoyiguize/372.html （2026-11 简表）
- 大商所期权系列是否上市：期货公司转发的交易所申报费表 http://www.xdsfutures.com.cn/uploadfile/xds/month_2601/20260114044219368.pdf

## 可信度

| 交易所 | 期货保证金 | 期货开仓/平昨 | 期货平今 | 期权交易/行权费 |
| --- | --- | --- | --- | --- |
| CFFEX | official | official | official（收取率） | official |
| CZCE | official | official | official | official |
| SHFE | official | official | broker_proxy | official；平今 estimated |
| DCE | broker_proxy | broker_proxy | broker_proxy | 未取得 |
| GFEX | official | broker_proxy | broker_proxy | 未取得（合约列表 official） |

## 没有拿到的内容

- 中金所 2026-12 多数交易日（含 12-11）的 jscs CSV 返回网站 404 页，最近成功文件见 snapshots。示例链接 http://www.cffex.com.cn/sj/jscs/202612/11/20261211_1.csv 。
- 大商所 http://www.dce.com.cn/publicweb/businessguidelines/exportFutAndOptSettle.html 返回 HTTP 412，官方结算参数与期权手续费未下载。
- 广期所 loadDayList 只有保证金、涨跌停和限仓，没有手续费；不接受交易日参数，无法回放近一个月。
- 上期所 js 日文件的 TTRADE* 字段不是平今（数值始终约为开仓费一半，与套保减半一致）。平今来自第三方表。
- 上期所、能源中心合约混在同一 js 文件。bc、sc、lu、nr、ec 及其期权未写入上期所记录。
- 大商所、广期所期权的交易手续费和行权费没有交易所原文，fees.json 未估算这两处期权费。
- duokongzhidao.com 抓取时 TLS 吊销检查失败，未用作数据源。
- 宽源量化页面默认只展示每个品种一行（主力或代表合约），不是全部月份。

## 阅读时要注意

- 中金所平今仓收取率 1000% = 开仓手续费 × 10；0% = 平今免收；100% = 平今按开仓标准。
- 大商所焦炭、生猪等平今高于平昨的品种：日内开仓也按平今标准收取。`fee_open` 写的是非日内开仓，`fee_open_intraday` 写日内开仓。
- 近月保证金通常高于远月，差值在 `contract_overrides` 和结算快照的 min/max 里。
- 期货公司对客户的实际手续费和保证金会在交易所标准上加收，本目录记录的是交易所标准或对其的转载，不是某一家期货公司的报价。


## 大商所补充说明

- 官网 `tradingParam` 接口需 API Key + Bearer Token（返回「无token」），本次未能直连官方手续费 JSON。
- 日交易参数频道：http://www.dce.com.cn/dce/channel/list/180.html
- 交叉校准：https://hq.9qihuo.com/shouxufei/jiaoyisuo/DCE （标注交易所标准列，2026-12-11）
- 交叉校准：https://duokongzhidao.com/dce/
- 合并结果：`data/raw/dce_fees_merged.json`；前端 `data/fees.json` 中 DCE 条目已更新（含开/平昨/平今分列，焦炭/生猪日内加收）。
