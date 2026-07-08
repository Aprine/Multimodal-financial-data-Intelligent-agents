<div align="center">

# FinGraph Intelligence

**美股期权知识图谱 · 数值定价 · 智能决策分析平台**

把 Yahoo Finance 行情、期权定价模型与图谱关系分析汇集到一个专业 B 端 Dashboard。

![React](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?logo=fastapi&logoColor=white)
![TypeScript](https://img.shields.io/badge/TypeScript-5-3178C6?logo=typescript&logoColor=white)
![License](https://img.shields.io/badge/license-MIT-7C65FF)

</div>

> [!IMPORTANT]
> 本项目用于量化研究与教学，不构成投资建议。Yahoo Finance 数据仅按其服务条款用于研究，请勿将演示数据视为交易所实时行情。

## Collaborators

- [@peninsula824](https://github.com/peninsula824)

## 核心能力

- **知识图谱分析**：构建“股票—期权—定价模型—波动率—宏观因子—风险信号”关系网络，支持缩放、拖拽、框选和力导向/树形/环形布局。
- **实时数据同步**：输入或选择美股代码，从 Yahoo Finance Chart API 拉取日线并安全落盘；网络异常时回退本地 AAPL 快照。
- **数值定价引擎**：复用原项目 Black–Scholes–Merton、Monte Carlo、Euler–Maruyama、Milstein 与 SMA/EMA/GARCH(1,1) 模型。
- **智能决策面板**：风险评分、关系占比、活跃趋势、模型 RMSE、异常预警与压力情景推演。
- **高保真 Web UI**：为 1920×1080 全屏工作台设计，自适应常见桌面分辨率，中文字体与状态反馈完整。

## 架构

```text
Yahoo Finance ──> FastAPI 数据服务 ──> React / TypeScript Dashboard
                       │                         │
                       ├─ 本地行情与期权链       ├─ React Flow 知识图谱
                       ├─ BSM / MC / Euler       ├─ Recharts 指标图表
                       ├─ Milstein / GARCH       └─ 决策推演交互
                       └─ 图谱与风险聚合 API
```

## 快速开始

环境要求：Python 3.10+、Node.js 20+。

```bash
# 1. 安装后端
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements-dev.txt

# 2. 安装前端
cd web
npm install

# 3. 分别启动（两个终端）
uvicorn api.main:app --reload --port 8000
cd web && npm run dev
```

访问 [http://localhost:5173](http://localhost:5173)，API 文档位于 [http://localhost:8000/docs](http://localhost:8000/docs)。

也可以用 Docker 一条命令启动生产构建：

```bash
docker compose up --build
```

然后打开 [http://localhost:8000](http://localhost:8000)。

## API

| 方法 | 路径 | 用途 |
|---|---|---|
| `GET` | `/api/dashboard?ticker=AAPL` | 图谱、行情、模型与风险聚合数据 |
| `POST` | `/api/market/sync` | 从 Yahoo 同步指定美股日线 |
| `POST` | `/api/data/import` | 校验并导入 CSV/JSON 研究数据 |
| `POST` | `/api/analysis/price` | BSM 期权估值与近似 Delta |
| `POST` | `/api/analysis/scenario` | 价格/波动率压力情景推演 |
| `GET` | `/api/health` | 服务健康检查 |

## 项目结构

```text
api/                    # FastAPI 路由、Yahoo 数据服务、图谱聚合
web/src/                # React Dashboard、知识图谱与可视化组件
src/pricing/            # BSM / MC / Euler / Milstein 定价内核
src/volatility/         # SMA / EMA / GARCH 波动率模型
data/                   # Yahoo 股票、期权与宏观数据
outputs/                # 回测结果、RMSE 表格与研究图表
tests/                  # API 回归测试
.github/workflows/      # GitHub Actions
```

## 原始研究流水线

Web 平台不会破坏原有研究工作流。仍可执行：

```bash
python run_pipeline.py --config config/project_config.yaml
```

它会完成数据清洗、收益分布、波动率估计、滚动期权定价与误差评估，并写入 `outputs/`。

## 开源贡献

欢迎提交 Issue 和 Pull Request。推荐新增数据源时保留本地回退，新增模型时同时补充 API 测试与模型误差说明。

MIT © 2026 FinGraph contributors
