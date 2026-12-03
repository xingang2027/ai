# API参考文档

## 核心模块 (src.core)

### MT5Connector

MT5连接器类，提供与MetaTrader 5的完整交互功能。

```python
from src.core.mt5_connector import MT5Connector

# 初始化
config = {
    'login': 123456,
    'password': 'your_password',
    'server': 'YourServer',
    'symbol': 'XAUUSD'
}
connector = MT5Connector(config)

# 连接MT5
if connector.connect():
    # 获取历史数据
    df = connector.get_historical_data("XAUUSD", mt5.TIMEFRAME_H4, bars=1000)

    # 获取实时价格
    prices = connector.get_current_prices(["XAUUSD"])

    # 获取持仓
    positions = connector.get_all_positions()
```

#### 主要方法

- `connect()` - 建立MT5连接
- `disconnect()` - 断开MT5连接
- `get_historical_data(symbol, timeframe, bars)` - 获取历史K线数据
- `get_current_prices(symbols)` - 获取当前报价
- `get_all_positions()` - 获取所有持仓
- `get_account_info()` - 获取账户信息

---

### DailyRiskController

每日风险控制器，管理交易风险。

```python
from src.core.risk_controller import DailyRiskController

config = {
    'daily': {
        'profit_target': 2.5,
        'max_loss': 2.5,
        'forced_liquidation': 2.5
    }
}

controller = DailyRiskController(config, initial_capital=10000.0)

# 更新净值
status = controller.update_equity(10500.0)

# 检查是否允许交易
allowed, reason = controller.check_trading_permission()
```

#### 主要方法

- `update_equity(equity)` - 更新当前净值
- `check_trading_permission()` - 检查是否允许交易
- `reset_daily()` - 重置每日状态
- `get_daily_stats()` - 获取每日统计

---

### OrderExecutor

订单执行器，管理订单的发送、修改和关闭。

```python
from src.core.order_executor import OrderExecutor, OrderType

executor = OrderExecutor(connector)

# 发送市价单
result = executor.send_market_order(
    symbol="XAUUSD",
    order_type=OrderType.BUY,
    volume=0.1,
    sl=2000.00,
    tp=2050.00
)

# 平仓
executor.close_position(ticket=12345)
```

#### 主要方法

- `send_market_order(symbol, order_type, volume, sl, tp)` - 发送市价单
- `send_pending_order(...)` - 发送挂单
- `modify_order(ticket, sl, tp)` - 修改订单
- `close_position(ticket)` - 平仓
- `close_partial(ticket, volume)` - 部分平仓

---

## 智能体模块 (src.agents)

### BaseAgent

所有智能体的基类。

```python
from src.agents.base_agent import BaseAgent

class MyAgent(BaseAgent):
    def __init__(self):
        super().__init__("MyAgent", {"param": 123})

    def analyze(self, data):
        # 分析逻辑
        return result
```

### TechnicalAgent

技术分析智能体，分析价格图表和技术指标。

```python
from src.agents.technical_agent import TechnicalAgent

agent = TechnicalAgent()
result = agent.analyze(market_data)
```

### RiskAgent

风险评估智能体，评估交易风险。

```python
from src.agents.risk_agent import RiskAgent

agent = RiskAgent()
assessment = agent.evaluate(account_info)
```

### TradingSignal

交易信号数据结构。

```python
from src.agents.signal_types import TradingSignal, SignalType, create_signal

signal = create_signal(
    signal_type=SignalType.BUY,
    confidence=0.85,
    reason="Strong uptrend"
)
```

#### SignalType 枚举

- `BUY` - 买入信号
- `SELL` - 卖出信号
- `HOLD` - 观望信号

---

## AI模型模块 (src.ai_models)

### FeatureExtractor

特征提取器，从原始数据中提取技术指标特征。

```python
from src.ai_models.feature_engineering import FeatureExtractor

extractor = FeatureExtractor()
features = extractor.extract(price_data)
```

### LSTMTrendPredictor

LSTM趋势预测模型。

```python
from src.ai_models.lstm_trend_predictor import LSTMTrendPredictor

model = LSTMTrendPredictor(model_path="models/lstm_best.pth")
prediction = model.predict(features)
```

### MultiScaleCNN

多尺度CNN模型。

```python
from src.ai_models.multiscale_cnn import iTransformerWithMultiScale

model = iTransformerWithMultiScale(input_dim=72, hidden_dim=64)
output = model(input_data)
```

---

## 工具模块 (src.utils)

### setup_logger

配置日志系统。

```python
from src.utils.logger import setup_logger

logger = setup_logger("my_module", log_file="logs/my_module.log")
logger.info("日志消息")
```

---

## 配置文件 (config/mt5_config.yaml)

主配置文件结构：

```yaml
# MT5连接配置
mt5:
  auto_login:
    enabled: true
    login: 123456
    password: "password"
    server: "Server"
  symbol: "XAUUSD.s"

# 交易参数
trading:
  enabled: true
  timeframe_primary: "H4"
  timeframe_entry: "M5"
  position:
    max_positions: 3
    max_positions_per_day: 5

# 风险管理
risk_management:
  daily_loss_limit_pct: 5.0
  max_drawdown_limit_pct: 15.0
```
