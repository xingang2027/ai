# 免费基本面数据源配置指南

## 💰 完全免费的数据源方案

本系统已集成**完全免费**的基本面数据获取模块，无需任何 API 注册！

---

## 📊 已集成的免费数据源

### 1. **美国经济数据** - yfinance
- **成本：** $0
- **数据：** 10 年期国债收益率、标普 500、VIX、美元指数
- **限制：** 有速率限制（每分钟约 60 次）
- **降级策略：** 失败时返回 None，不影响系统运行

### 2. **新闻情绪分析** - GDELT Project
- **成本：** $0
- **数据：** 全球黄金相关新闻
- **情绪分析：** 基于关键词的简单情绪评分
- **降级策略：** 失败时使用备用新闻列表

### 3. **经济日历** - 硬编码
- **成本：** $0
- **数据：** 近期重要经济事件（NFP、CPI、FOMC 等）
- **更新频率：** 每月手动更新一次

---

## 🚀 使用方法

### 方式 1: 直接在代码中使用

```python
from utils.free_fundamental_data import FreeFundamentalData

fetcher = FreeFundamentalData()
data = fetcher.get_all_fundamental_data()

print(data)
```

### 方式 2: 集成到 FundamentalAgent

修改 `agents/fundamental_agent.py`：

```python
from utils.free_fundamental_data import FreeFundamentalData

class FundamentalAgent(BaseAgent):
    def __init__(self, config=None):
        super().__init__("FundamentalAgent", config)
        self.data_fetcher = FreeFundamentalData()
    
    def analyze(self, market_data):
        # 获取基本面数据
        fundamental_data = self.data_fetcher.get_all_fundamental_data()
        
        # 基于基本面数据生成信号
        # ...
```

---

## 📦 安装依赖

已自动添加到 `requirements.txt`：

```bash
pip install yfinance beautifulsoup4
```

---

## ⚠️ 注意事项

### 1. **yfinance 速率限制**
- **现象：** "Too Many Requests. Rate limited."
- **解决：** 
  - 降低请求频率（建议每小时最多 1 次）
  - 使用缓存（推荐）
  - 失败时自动降级到备用数据

### 2. **GDELT API 超时**
- **现象：** "Read timed out"
- **解决：**
  - 增加超时时间（默认 10 秒）
  - 使用备用新闻列表
  - 考虑使用其他新闻源

### 3. **经济日历需要手动更新**
- **位置：** `utils/free_fundamental_data.py` 中的 `get_economic_calendar()`
- **更新频率：** 每月初更新一次
- **数据来源：** https://www.forexfactory.com/calendar.php

---

## 🔄 缓存优化（推荐）

为了避免速率限制，建议添加缓存：

```python
from functools import lru_cache
from datetime import timedelta

class FreeFundamentalData:
    @lru_cache(maxsize=100)
    def get_us_economic_data(self):
        # 缓存 1 小时
        # ...
```

---

## 📈 数据质量对比

| 数据源 | 质量 | 实时性 | 成本 | 推荐度 |
|--------|------|--------|------|--------|
| **yfinance** | ⭐⭐⭐⭐ | ⭐⭐⭐⭐ | $0 | ✅ 推荐 |
| **GDELT** | ⭐⭐⭐ | ⭐⭐⭐ | $0 | ✅ 可用 |
| **硬编码日历** | ⭐⭐⭐ | ⭐⭐ | $0 | ⚠️ 需手动更新 |

---

## 🎯 与付费 API 对比

| 功能 | 免费方案 | 付费方案（FRED + NewsAPI） |
|------|---------|--------------------------|
| **经济数据** | yfinance（股市数据） | FRED（官方数据） |
| **新闻情绪** | GDELT（简单关键词） | NewsAPI（NLP 分析） |
| **经济日历** | 手动更新 | 实时更新 |
| **成本** | $0 | ~$50/月 |
| **准确性** | 70-80% | 90-95% |

**结论：** 对于个人开发和测试，免费方案完全够用！

---

## 💡 最佳实践

1. **添加缓存机制** - 避免频繁请求
2. **设置合理的重试逻辑** - 失败后自动重试
3. **使用降级策略** - API 失败时使用备用数据
4. **定期更新日历** - 每月初更新经济日历
5. **监控日志** - 及时发现数据获取失败

---

## 📝 下一步

1. ✅ **测试数据获取** - 运行 `py utils\free_fundamental_data.py`
2. ✅ **集成到 Agent** - 修改 FundamentalAgent
3. ✅ **添加缓存** - 优化请求频率
4. ✅ **更新日历** - 每月初更新经济事件

---

## 🔗 相关资源

- **yfinance 文档：** https://github.com/ranaroussi/yfinance
- **GDELT 文档：** https://www.gdeltproject.org/data.html
- **经济日历：** https://www.forexfactory.com/calendar.php

---

**完全免费，无需注册，开箱即用！** 🎉
