# Fee Play · 中国五所期货/期权手续费模拟

弄清量化交易时，**期货与期权**的交易所手续费、平今、手续费返还（交返）、申报费（流量费）如何计算，并提供本地模拟买卖开平。

## 覆盖交易所

| 代码 | 名称 | 官网 |
| --- | --- | --- |
| CFFEX | 中国金融期货交易所 | https://www.cffex.com.cn/ |
| CZCE | 郑州商品交易所 | https://www.czce.com.cn/ |
| DCE | 大连商品交易所 | http://www.dce.com.cn/ |
| SHFE / INE | 上海期货交易所 / 上期能源 | https://www.shfe.com.cn/ |
| GFEX | 广州期货交易所 | http://www.gfex.com.cn/ |

## 在线访问

GitHub Pages：https://luqc123.github.io/fee-play-cursor/

仓库：https://github.com/luqc123/fee-play-cursor

- 期货模拟：`/public/`
- 现货/港股：`/public/spot.html`
- 券商分层：`/public/broker.html`
- 期货交返：`/public/rules.html`

## 质量保障

```bash
npm test                  # Node：手续费引擎 / 分享状态
python -m pytest tests/python -q   # 数据完整性 + freshness
```

GitHub Actions：`CI`（push/PR）、`Deploy GitHub Pages`、`Refresh fee data`（每周一 02:30 UTC 尝试抓取；抓取失败则只更新 freshness，不强制改费率）。

顶栏由 `site_chrome.js` 注入（轻量收敛重复 HTML，非整站 SPA）。期货/现货页支持「常见路径」示例与本地收藏。

## 本地快速开始

```bash
# 1) 抓取/整理近月交易与结算参数
python scripts/fetch_exchange_data.py

# 2) 启动本地站点（必须用 HTTP，勿直接 file://）
python scripts/serve_utf8.py
# 或: python -m http.server 8080
```

浏览器打开：http://127.0.0.1:8080/public/

- 模拟交易：`/public/index.html`
- 交返与申报费：`/public/rules.html`
- 数据来源：`/data/sources.md`
- 规则长文：`/research/fee_rebate_flow_fees.md`

## 目录

```
data/           # 抓取结果 fees.json / instruments.json / raw/
public/         # 前端站点
research/       # 交返、申报费调研与证据
scripts/        # 数据采集脚本
```

## 数据质量说明

- **official**：直接来自交易所公开文件/接口（如中金所结算 CSV、郑商所结算 TXT、广期所日交易参数 API）。
- **broker_proxy**：交易所动态页/反爬导致未能稳定下载时，用期货公司手续费公示中的**交易所口径**交叉整理，并在页面标注。
- 页面计算为**交易所手续费估算**，不含期货公司加收、投保基金；交返是否到客户账户取决于与期货公司合同。

## 重新抓数

```bash
python scripts/fetch_exchange_data.py
```

郑商所近月结算参数会落到 `data/raw/czce_*.txt`；中金所 CSV 落到 `data/raw/cffex_*.csv`。
