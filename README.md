# Finance Fabric

仿照 Knowledge Fabric 视觉语言与本地全栈架构搭建的个人金融研究工作台（Python 3 标准库后端 + 原生 HTML/CSS/JS + Apache ECharts）。

## 核心特性

- **左栏右主区布局**：左侧为 2 层 Tab 金融工作栏（支持拖拽分隔条调整宽度），右侧主展示区呈现走势图表、核心 KPI、观察要点与数据明细。
- **双层 Tab 导航**：
  - **宏观**：指数走势 / 两融资金 / 宏观指标
    - 中证全指的「每日量价观察」独立于下方周期选择，展示官方日 K、5/20 日均线及成交量（亿股，非成交额），可缩放最近 250 个交易日。解读使用行情所示日期，对比此前 20 日均量与同期沪深 300 收益；仅有模拟数据时不展示。
    - 中证 A500 的市盈率 TTM 图按所选区间和周期计算危险值（80% 分位）、中位数和机会值（20% 分位）。周线取每周在区间内最后一个有效交易日的样本，分位数使用线性插值。
  - **微观**：行业概览 / 板块轮动 / 行业研报
  - **我的**：持有股票 / 持有基金 / 持仓总览（支持本地新增、编辑、删除持仓，数据保存在 `data/portfolio.json`）
  - **读书 → 我的**：划选原文可加入笔记。笔记按当前页码和页内原文顺序排列；点击笔记可在翻页或滚动模式中定位原文，并以 20% 不透明度的黄色背景标出选段。
- **复用 Knowledge Fabric 大模型与密钥**：`llm_client.py` 自动加载当前目录 `.env`，未配置的 `LLM_API_URL` / `LLM_API_KEY` / `LLM_AUTH_MODE` / `LLM_MODEL` 自动回退读取 `../Hackathon-KnowledgeFabric/.env`（密钥仅在服务端使用，绝不暴露给浏览器）。
- **AI 研究助手**：主展示区内置「一键 AI 解读」与「针对当前标的追问」，自动携带当前选中的指标/行业/持仓数据快照。

## 启动与测试

```powershell
# 启动本地服务（默认 http://127.0.0.1:4174）
C:\Python313\python.exe server.py

# 运行单元测试
C:\Python313\python.exe -m unittest discover -s tests -v
```

## 后续扩展真实数据源

在 `data_provider.py` 中，通过 `FinanceDataProvider.register_handler(domain, category, handler)` 即可按分类接入 AkShare、东方财富、Tushare 等真实行情与宏观数据接口，前端图表与 AI 助手无需改动。
