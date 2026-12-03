# AI 自动化黄金交易系统 v3.0.0

一个专业级的 AI 驱动自动化交易系统，专为现货黄金 (XAUUSD) 设计，集成 MT5 执行、多智能体协作、自主学习和严格风控体系。

---

## 🎯 核心特性

### 交易目标
- ✅ **日盈利目标**: 2.5%（触发后当日停止交易）
- ✅ **日最大回撤**: 2.5%（触发后强平并暂停交易）
- ✅ **日均交易次数**: 2-5 笔高质量订单
- ✅ **持仓风格**: 日内短线为主，多周期共振（4H 趋势 + 5M 入场）

### 核心功能
- 🤖 **多智能体分析系统**: 技术分析、基本面分析、情绪分析、风险管理四大 Agent 协作
- 📈 **AI 信号生成**: LSTM/Transformer 趋势预测 + CNN 入场信号识别
- 🛡️ **专业级风控**: 日内风险控制 + 动态止损 + 智能仓位管理
- 🔄 **持续学习**: 每日复盘 + 回测验证 + 模型迭代优化
- 🧠 **Self-Improving Agent**: 入场点优化、贝叶斯超参数优化、深度性能评估

---

## 🏗️ 系统架构

```
d:\AI交易\
├── src/                          # 源代码目录
│   ├── agents/                   # 智能体模块
│   ├── ai_models/                # AI 模型
│   ├── core/                     # 核心模块
│   ├── backtest/                 # 回测引擎
│   ├── utils/                    # 工具函数
│   ├── api/                      # API 服务
│   └── live_trading_engine.py    # 实盘交易引擎
├── config/                       # 配置文件目录
│   └── mt5_config.yaml           # 主配置文件
├── frontend/                     # 前端界面
├── data/                         # 数据目录
│   ├── historical/               # 历史数据
│   ├── models/                   # 训练好的模型
│   └── logs/                     # 日志文件
├── tests/                        # 测试目录
├── scripts/                      # 工具脚本
│   ├── diagnostics/              # 诊断脚本
│   └── utilities/                # 实用工具
├── archive/                      # 归档文件
├── main.py                       # 统一主入口
├── requirements.txt              # Python 依赖
├── pyproject.toml                # 项目配置
├── start_live_trading.bat        # Windows 启动脚本
└── README.md                     # 本文档
```

---

## 🚀 快速开始

### 1. 环境准备

**系统要求**:
- Windows 10/11 Pro
- Python 3.9 或更高版本
- MetaTrader 5 Terminal

**安装步骤**:
```bash
# 1. 进入项目目录
cd d:\AI交易

# 2. 创建虚拟环境（如果尚未创建）
python -m venv .venv

# 3. 激活虚拟环境
.venv\Scripts\activate

# 4. 安装 Python 依赖
pip install -r requirements.txt

# 5. 下载并安装 MT5 Terminal
# 下载地址：https://www.metatrader5.com/zh/download
```

### 2. 配置 MT5

编辑 `config/mt5_config.yaml`，修改以下部分：
```yaml
mt5:
  auto_login:
    enabled: true
    login: 249026                  # 您的 MT5 账号
    password: "Mk099384!"         # 您的 MT5 密码
    server: "DooTechnology-Demo"   # 您的 MT5 服务器
  symbol: "XAUUSD.s"               # 交易品种
```

### 3. 启动系统

**方式一：使用启动脚本（推荐）**
```bash
start_live_trading.bat
```

**方式二：手动启动**
```bash
# 激活虚拟环境
.venv\Scripts\activate

# 运行健康检查
python main.py health

# 启动实盘交易
python main.py live
```

---

## 📚 使用指南

### 运行模式

系统支持多种运行模式：

```bash
# 实盘交易模式
python main.py live

# 模拟交易模式
python main.py paper

# 回测模式
python main.py backtest

# 系统健康检查
python main.py health

# 显示帮助
python main.py help
```

### 配置说明

所有配置集中在 `config/mt5_config.yaml` 中，包含：

- **MT5 连接**: 账号、密码、服务器、交易品种
- **交易参数**: 仓位大小、交易时间、订单类型
- **风险管理**: 亏损限制、止损止盈、连续亏损保护
- **Self-Improving Agent**: 高级功能配置
- **AI 模型**: 模型选择和训练配置
- **日志和监控**: 日志级别、WebSocket 设置

---

## 🔧 开发指南

### 项目结构说明

| 目录 | 说明 |
|------|------|
| `src/agents/` | 多智能体系统（技术、基本面、情绪、风控、Self-Improving等） |
| `src/ai_models/` | AI模型（LSTM、CNN、Multi-Scale、Transformer等） |
| `src/core/` | 核心模块（MT5连接器、订单执行器、风控控制器） |
| `src/backtest/` | 回测引擎和工具 |
| `src/utils/` | 工具函数（日志、数据处理等） |
| `src/api/` | API服务和模拟交易系统 |
| `config/` | 配置文件 |
| `frontend/` | 前端监控界面 |
| `scripts/` | 诊断和实用脚本 |
| `tests/` | 测试代码 |
| `archive/` | 旧版本和冗余文件归档 |

### 代码规范

- 使用 Python 3.9+ 语法
- 遵循 PEP 8 代码风格
- 添加必要的文档字符串
- 编写单元测试（放在 `tests/` 目录）

---

## ⚠️ 风险警告

量化交易存在亏损风险，请勿投入无法承受损失的资金。
过往业绩不代表未来表现。
本系统仅供学习研究，不构成投资建议。

---

## 📄 许可证

MIT License

---

**创建日期**: 2026-04-03
**版本**: v3.0.0
**最后更新**: 2026-05-24

---

<div align="center">

**⚠️ 交易有风险，投资需谨慎**

Built with ❤️ by AI Trading System Team

</div>
