"""
DeepSeek API 分析器

为 AI 交易系统提供深度语义分析能力
支持新闻、市场数据、交易建议的智能分析
支持异步调用提升性能
"""

import os
import json
import asyncio
import aiohttp
import requests
from typing import Dict, Optional, List, Literal
from loguru import logger
from datetime import datetime
from pydantic import BaseModel, Field
from .deepseek_cache import get_cache, DeepSeekCache
from .deepseek_monitor import get_monitor, DeepSeekMonitor
from .deepseek_historical import get_historical_analyzer, HistoricalAnalyzer
from .deepseek_templates import get_template_manager, SymbolTemplateManager
from .deepseek_cost_control import get_cost_controller, DynamicCostController


# ✅ Pydantic 数据模型（增强 JSON 解析）
class KeyDataPoint(BaseModel):
    """关键数据点"""
    metric: str = Field(..., description="指标名称")
    value: str = Field(..., description="具体数值")
    change: Optional[str] = Field(None, description="变化情况")
    significance: Optional[str] = Field(None, description="重要性说明")


class MarketImpact(BaseModel):
    """市场影响"""
    short_term: str = Field(..., description="短期影响（1-3天）")
    medium_term: str = Field(..., description="中期影响（1-4周）")


class NewsAnalysisResult(BaseModel):
    """新闻分析结果（结构化）"""
    summary: str = Field(..., description="核心观点总结", max_length=200)
    sentiment: Literal['bullish', 'bearish', 'neutral'] = Field(..., description="情感倾向")
    confidence: float = Field(..., ge=0.0, le=1.0, description="置信度")
    impact_level: Literal['high', 'medium', 'low'] = Field(..., description="影响程度")
    key_data_points: List[KeyDataPoint] = Field(default_factory=list, description="关键数据点")
    market_impact: Optional[MarketImpact] = Field(None, description="市场影响")
    risk_factors: List[str] = Field(default_factory=list, description="风险因素")
    related_assets: List[str] = Field(default_factory=list, description="相关资产")
    
    class Config:
        extra = 'allow'  # 允许额外字段


class TradingRecommendation(BaseModel):
    """交易建议"""
    action: Literal['buy', 'sell', 'hold'] = Field(..., description="操作建议")
    entry_price: Optional[float] = Field(None, description="入场价格")
    stop_loss: Optional[float] = Field(None, description="止损价格")
    take_profit_1: Optional[float] = Field(None, description="第一目标位")
    take_profit_2: Optional[float] = Field(None, description="第二目标位")
    position_size: Optional[str] = Field(None, description="仓位大小")
    risk_reward_ratio: Optional[float] = Field(None, description="盈亏比")


class MarketAnalysisResult(BaseModel):
    """市场分析结果（结构化）"""
    overall_trend: Literal['bullish', 'bearish', 'sideways'] = Field(..., description="整体趋势")
    confidence: float = Field(..., ge=0.0, le=1.0, description="置信度")
    key_factors: List[str] = Field(default_factory=list, description="关键因素")
    trading_recommendation: Optional[TradingRecommendation] = Field(None, description="交易建议")
    reasoning: Optional[str] = Field(None, description="分析理由", max_length=500)
    risk_level: Optional[Literal['low', 'medium', 'high']] = Field(None, description="风险等级")
    time_horizon: Optional[Literal['short_term', 'medium_term', 'long_term']] = Field(None, description="时间周期")
    
    class Config:
        extra = 'allow'


class DeepSeekAnalyzer:
    """
    DeepSeek API 分析器
    
    功能：
    - 新闻深度分析（情感、影响、关键数据）
    - 市场趋势解读
    - 交易建议生成
    - 结构化 JSON 输出
    - 双模型自动切换（快速分析 vs 深度分析）
    """
    
    def __init__(self, api_key: Optional[str] = None):
        """
        初始化 DeepSeek 分析器
        
        Args:
            api_key: DeepSeek API Key（可选，从环境变量读取）
        """
        self.api_key = api_key or os.getenv("DEEPSEEK_API_KEY")
        self.base_url = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com/v1")
        
        self.fast_model = os.getenv("DEEPSEEK_FAST_MODEL", "deepseek-v4-flash")
        self.deep_model = os.getenv("DEEPSEEK_DEEP_MODEL", "deepseek-v4-pro")
        
        if not self.api_key:
            logger.warning("⚠️  DeepSeek API Key 未配置")
            self.enabled = False
        else:
            self.enabled = True
            logger.info(f"✅ DeepSeek 分析器已启用")
            logger.info(f"   快速模型: {self.fast_model}")
            logger.info(f"   深度模型: {self.deep_model}")
            logger.info(f"   Base URL: {self.base_url}")
        
        # 请求头
        self.headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        
        # 统计信息
        self.total_requests = 0
        self.total_tokens = 0
        self.total_cost = 0.0
        
        # ✅ 新增：异步会话
        self._session = None
        
        # ✅ 新增：缓存层
        self.cache: DeepSeekCache = get_cache(max_size=100, ttl_seconds=3600)
        
        # ✅ 新增：监控器
        self.monitor: DeepSeekMonitor = get_monitor(
            daily_cost_limit=1.0,
            monthly_cost_limit=30.0,
            min_success_rate=90.0,
            max_response_time=10.0
        )
        
        # ✅ P1 优化：历史分析器
        self.historical_analyzer: HistoricalAnalyzer = get_historical_analyzer()
        
        # ✅ P1 优化：模板管理器
        self.template_manager: SymbolTemplateManager = get_template_manager()
        
        # ✅ P1 优化：成本控制器
        self.cost_controller: DynamicCostController = get_cost_controller(
            daily_budget=1.0,
            monthly_budget=30.0,
            min_analysis_interval_minutes=30
        )
    
    async def _get_session(self):
        """获取或创建异步会话"""
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession(
                headers=self.headers,
                timeout=aiohttp.ClientTimeout(total=30)
            )
        return self._session
    
    async def close(self):
        """关闭异步会话"""
        if self._session and not self._session.closed:
            await self._session.close()
            logger.info("✅ DeepSeek 异步会话已关闭")
    
    def select_model(self, task_type: str = "fast") -> str:
        """
        根据任务类型选择合适的模型
        
        Args:
            task_type: 任务类型 ("fast" 快速分析, "deep" 深度分析)
        
        Returns:
            选中的模型名称
        """
        if task_type == "deep":
            return self.deep_model
        return self.fast_model
    
    def analyze_news(self, news_text: str, symbol: str = "", max_tokens: int = 512, task_type: str = "fast", price: float = 0) -> Dict:
        """
        深度分析金融新闻
        
        Args:
            news_text: 新闻文本内容
            symbol: 相关交易品种（可选）
            max_tokens: 最大生成长度
            task_type: 任务类型 ("fast" 快速分析, "deep" 深度分析)
            price: 当前价格（可选）
            
        Returns:
            结构化分析结果（JSON 格式）
        """
        if not self.enabled:
            return {
                "error": "DeepSeek API 未配置",
                "sentiment": "neutral",
                "confidence": 0.5
            }
        
        # ✅ 检查缓存
        cached_result = self.cache.get(news_text, symbol)
        if cached_result:
            logger.info(f"💾 [缓存命中] 直接返回缓存结果")
            return cached_result
        
        # ✅ P1: 检查是否应该分析（成本控制）
        cost_decision = self.cost_controller.should_analyze(
            symbol=symbol,
            current_volatility=1.0,  # TODO: 从外部传入实际波动性
            is_trading_hours=True,
            high_impact_event_soon=False
        )
        
        if not cost_decision['should_analyze']:
            logger.warning(f"⚠️  成本控制: {cost_decision['reason']}")
            return {
                "error": cost_decision['reason'],
                "sentiment": "neutral",
                "confidence": 0.5,
                "cost_controlled": True
            }
        
        logger.info(f"📰 DeepSeek 分析新闻 ({len(news_text)} 字符)")
        
        start_time = datetime.now()
        
        # ✅ P1: 使用定制化 Prompt
        customized_prompt = self.template_manager.customize_prompt(symbol, news_text)
        
        price_display = f"${price:,.2f}" if price > 0 else "未知"
        
        prompt = f"""你是一位专业的金融分析师和交易员，擅长分析市场新闻对交易品种的影响。

交易品种: {symbol}
当前价格: {price_display}

请仔细分析以下新闻内容，判断对{symbol}的影响，并给出明确的投资建议。

新闻内容：
{news_text}

分析要求：
1. 根据新闻内容判断市场情绪（bullish看多/bearish看空/neutral中性）
2. 评估判断的置信度（0-1之间）
3. 分析新闻的影响级别（high高/medium中/low低）
4. 预测短期和中期市场影响
5. 列出关键风险因素

**必须严格按照以下 JSON 格式输出，不要添加任何额外文字！**

{{
  "summary": "核心观点总结（50字以内）",
  "sentiment": "bullish",
  "confidence": 0.85,
  "impact_level": "high",
  "key_data_points": [],
  "market_impact": {{
    "short_term": "上涨/下跌/震荡",
    "medium_term": "上涨/下跌/震荡"
  }},
  "risk_factors": [],
  "related_assets": []
}}

sentiment取值只能是: bullish, bearish, neutral
impact_level取值只能是: high, medium, low"""

        try:
            model_to_use = self.select_model(task_type)
            self.model = model_to_use
            
            payload = {
                "model": model_to_use,
                "messages": [
                    {"role": "user", "content": prompt}
                ],
                "max_tokens": max_tokens,
                "temperature": 0.3  # 降低温度提高确定性
            }
            
            response = requests.post(
                f"{self.base_url}/chat/completions",
                headers=self.headers,
                json=payload,
                timeout=30
            )
            
            response_time = (datetime.now() - start_time).total_seconds()
            
            if response.status_code != 200:
                logger.error(f"❌ DeepSeek API 请求失败: {response.status_code}")
                logger.error(f"   错误: {response.text}")
                
                # ✅ 记录监控数据
                self.monitor.record_request(
                    success=False,
                    response_time=response_time,
                    error=f"HTTP {response.status_code}"
                )
                
                return {
                    "error": f"API 请求失败: {response.status_code}",
                    "sentiment": "neutral",
                    "confidence": 0.5
                }
            
            result = response.json()
            content = result['choices'][0]['message']['content']
            usage = result.get('usage', {})
            
            # 解析 JSON
            analysis = self._extract_json(content)
            
            # 更新统计
            self.total_requests += 1
            tokens_used = usage.get('total_tokens', 0)
            self.total_tokens += tokens_used
            
            # 计算成本（¥2/M 输入, ¥3/M 输出）
            input_cost = usage.get('prompt_tokens', 0) / 1_000_000 * 2
            output_cost = usage.get('completion_tokens', 0) / 1_000_000 * 3
            cost = input_cost + output_cost
            self.total_cost += cost
            
            logger.info(f"✅ 新闻分析完成")
            logger.info(f"   情感: {analysis.get('sentiment')}")
            logger.info(f"   置信度: {analysis.get('confidence')}")
            logger.info(f"   影响程度: {analysis.get('impact_level')}")
            logger.info(f"   Tokens: {tokens_used}, 成本: ¥{cost:.4f}")
            
            # ✅ 记录监控数据
            self.monitor.record_request(
                success=True,
                response_time=response_time,
                cost=cost,
                tokens=tokens_used
            )
            
            # 添加元数据
            analysis['metadata'] = {
                'model': self.model,
                'tokens_used': tokens_used,
                'cost_yuan': round(cost, 4),
                'timestamp': datetime.now().isoformat()
            }
            
            # ✅ 存入缓存
            self.cache.set(news_text, symbol, analysis)
            
            # ✅ P1: 记录到历史分析器
            try:
                self.historical_analyzer.record_analysis(
                    symbol=symbol,
                    analysis_result=analysis,
                    price_at_analysis=0.0,  # TODO: 从外部传入实际价格
                    timestamp=datetime.now()
                )
            except Exception as e:
                logger.warning(f"⚠️  历史记录失败: {e}")
            
            # ✅ P1: 记录成本
            self.cost_controller.record_cost(cost)
            
            return analysis
            
        except Exception as e:
            logger.error(f"❌ DeepSeek 分析异常: {e}")
            
            # ✅ 记录监控数据
            response_time = (datetime.now() - start_time).total_seconds()
            self.monitor.record_request(
                success=False,
                response_time=response_time,
                error=str(e)
            )
            
            return {
                "error": str(e),
                "sentiment": "neutral",
                "confidence": 0.5
            }
    
    async def analyze_news_async(self, news_text: str, symbol: str = "", max_tokens: int = 512) -> Dict:
        """
        ✅ 异步版本：深度分析金融新闻（性能优化）
        
        Args:
            news_text: 新闻文本内容
            symbol: 相关交易品种（可选）
            max_tokens: 最大生成长度
            
        Returns:
            结构化分析结果（JSON 格式）
        """
        if not self.enabled:
            return {
                "error": "DeepSeek API 未配置",
                "sentiment": "neutral",
                "confidence": 0.5
            }
        
        # ✅ 检查缓存
        cached_result = self.cache.get(news_text, symbol)
        if cached_result:
            logger.info(f"💾 [异步-缓存命中] 直接返回缓存结果")
            return cached_result
        
        logger.info(f"📰 [异步] DeepSeek 分析新闻 ({len(news_text)} 字符)")
        
        prompt = f"""你是一位专业的金融分析师。请深入分析以下新闻，并**仅**以 JSON 格式输出结果。

{'交易品种: ' + symbol if symbol else ''}

新闻内容：
{news_text}

**重要：必须严格按照以下 JSON 格式输出，不要添加任何额外文字、解释或 Markdown 标记！**

{{
  "summary": "核心观点总结（100字以内）",
  "sentiment": "bullish",
  "confidence": 0.85,
  "impact_level": "high",
  "key_data_points": [
    {{
      "metric": "指标名称",
      "value": "具体数值",
      "change": "变化情况",
      "significance": "重要性说明"
    }}
  ],
  "market_impact": {{
    "short_term": "短期影响（1-3天）",
    "medium_term": "中期影响（1-4周）"
  }},
  "risk_factors": ["风险因素1", "风险因素2"],
  "related_assets": ["相关资产1", "相关资产2"]
}}

**再次强调：只输出 JSON，不要有任何其他内容！**"""

        try:
            payload = {
                "model": self.model,
                "messages": [
                    {"role": "user", "content": prompt}
                ],
                "max_tokens": max_tokens,
                "temperature": 0.3
            }
            
            session = await self._get_session()
            
            async with session.post(
                f"{self.base_url}/chat/completions",
                json=payload
            ) as response:
                if response.status != 200:
                    error_text = await response.text()
                    logger.error(f"❌ DeepSeek API 请求失败: {response.status}")
                    logger.error(f"   错误: {error_text}")
                    return {
                        "error": f"API 请求失败: {response.status}",
                        "sentiment": "neutral",
                        "confidence": 0.5
                    }
                
                result = await response.json()
                content = result['choices'][0]['message']['content']
                usage = result.get('usage', {})
                
                # 解析 JSON
                analysis = self._extract_json(content)
                
                # 更新统计
                self.total_requests += 1
                tokens_used = usage.get('total_tokens', 0)
                self.total_tokens += tokens_used
                
                # 计算成本
                input_cost = usage.get('prompt_tokens', 0) / 1_000_000 * 2
                output_cost = usage.get('completion_tokens', 0) / 1_000_000 * 3
                cost = input_cost + output_cost
                self.total_cost += cost
                
                logger.info(f"✅ [异步] 新闻分析完成")
                logger.info(f"   情感: {analysis.get('sentiment')}")
                logger.info(f"   Tokens: {tokens_used}, 成本: ¥{cost:.4f}")
                
                # 添加元数据
                analysis['metadata'] = {
                    'model': self.model,
                    'tokens_used': tokens_used,
                    'cost_yuan': round(cost, 4),
                    'timestamp': datetime.now().isoformat(),
                    'async': True
                }
                
                # ✅ 存入缓存
                self.cache.set(news_text, symbol, analysis)
                
                return analysis
                
        except Exception as e:
            logger.error(f"❌ [异步] DeepSeek 分析异常: {e}")
            return {
                "error": str(e),
                "sentiment": "neutral",
                "confidence": 0.5
            }
            analysis['metadata'] = {
                'source': 'deepseek',
                'model': self.model,
                'timestamp': datetime.now().isoformat(),
                'tokens_used': tokens_used,
                'cost': cost
            }
            
            return analysis
            
        except Exception as e:
            logger.error(f"❌ 新闻分析失败: {e}")
            return {
                "error": str(e),
                "sentiment": "neutral",
                "confidence": 0.5
            }
    
    def analyze_market_context(self, market_data: Dict, symbol: str = "") -> Dict:
        """
        分析市场上下文（技术面+基本面）
        
        Args:
            market_data: 市场数据字典
            symbol: 交易品种
            
        Returns:
            市场分析结果
        """
        if not self.enabled:
            return {"error": "DeepSeek API 未配置"}
        
        logger.info(f"📊 DeepSeek 分析市场上下文: {symbol}")
        
        # 构建市场数据摘要
        context = f"""交易品种: {symbol}

市场数据：
- 当前价格: {market_data.get('price', 'N/A')}
- 趋势: {market_data.get('trend', 'N/A')}
- RSI: {market_data.get('rsi', 'N/A')}
- MACD: {market_data.get('macd', 'N/A')}
- 支撑位: {market_data.get('support', 'N/A')}
- 阻力位: {market_data.get('resistance', 'N/A')}

经济数据：
{json.dumps(market_data.get('economic_data', {}), indent=2, ensure_ascii=False)}

新闻情绪：
{market_data.get('news_sentiment', 'N/A')}
"""
        
        prompt = f"""你是一位资深交易分析师。请根据以下市场信息，提供综合分析和交易建议。

**重要：必须严格按照 JSON 格式输出，不要添加任何额外文字！**

{context}

{{
  "overall_trend": "bullish",
  "confidence": 0.75,
  "key_factors": ["关键因素1", "关键因素2", "关键因素3"],
  "trading_recommendation": {{
    "action": "buy",
    "entry_price": 2650.0,
    "stop_loss": 2630.0,
    "take_profit_1": 2670.0,
    "take_profit_2": 2690.0,
    "position_size": "标准",
    "risk_reward_ratio": 2.0
  }},
  "reasoning": "分析理由（200字以内）",
  "risk_level": "medium",
  "time_horizon": "short_term"
}}

**只输出 JSON，不要有任何其他内容！**"""

        try:
            payload = {
                "model": self.model,
                "messages": [
                    {"role": "user", "content": prompt}
                ],
                "max_tokens": 512,
                "temperature": 0.3
            }
            
            response = requests.post(
                f"{self.base_url}/chat/completions",
                headers=self.headers,
                json=payload,
                timeout=30
            )
            
            if response.status_code != 200:
                logger.error(f"❌ API 请求失败: {response.status_code}")
                return {"error": f"API 请求失败: {response.status_code}"}
            
            result = response.json()
            content = result['choices'][0]['message']['content']
            usage = result.get('usage', {})
            
            analysis = self._extract_json(content)
            
            # 更新统计
            self.total_requests += 1
            self.total_tokens += usage.get('total_tokens', 0)
            input_cost = usage.get('prompt_tokens', 0) / 1_000_000 * 2
            output_cost = usage.get('completion_tokens', 0) / 1_000_000 * 3
            self.total_cost += input_cost + output_cost
            
            logger.info(f"✅ 市场分析完成")
            logger.info(f"   趋势: {analysis.get('overall_trend')}")
            logger.info(f"   建议: {analysis.get('trading_recommendation', {}).get('action')}")
            
            analysis['metadata'] = {
                'source': 'deepseek',
                'model': self.model,
                'timestamp': datetime.now().isoformat(),
                'tokens_used': usage.get('total_tokens', 0),
                'cost': input_cost + output_cost
            }
            
            return analysis
            
        except Exception as e:
            logger.error(f"❌ 市场分析失败: {e}")
            return {"error": str(e)}
    
    def batch_analyze_news(self, news_list: List[Dict], symbol: str = "") -> List[Dict]:
        """
        批量分析多条新闻
        
        Args:
            news_list: 新闻列表，每条包含 {'title': '', 'content': ''}
            symbol: 交易品种
            
        Returns:
            分析结果列表
        """
        if not self.enabled:
            return [{"error": "DeepSeek API 未配置"} for _ in news_list]
        
        logger.info(f"📰 批量分析 {len(news_list)} 条新闻")
        
        results = []
        for i, news in enumerate(news_list, 1):
            logger.info(f"   [{i}/{len(news_list)}] 分析中...")
            
            news_text = f"标题: {news.get('title', '')}\n内容: {news.get('content', '')}"
            result = self.analyze_news(news_text, symbol)
            results.append(result)
        
        logger.info(f"✅ 批量分析完成")
        return results
    
    async def batch_analyze_news_async(self, news_list: List[Dict], symbol: str = "", max_concurrent: int = 3) -> List[Dict]:
        """
        ✅ 异步批量分析（性能优化）
        
        Args:
            news_list: 新闻列表
            symbol: 相关交易品种
            max_concurrent: 最大并发数（避免触发限流）
            
        Returns:
            分析结果列表
        """
        logger.info(f"🚀 [异步] 开始批量分析 {len(news_list)} 条新闻 (并发: {max_concurrent})")
        
        # 创建信号量控制并发
        semaphore = asyncio.Semaphore(max_concurrent)
        
        async def analyze_with_semaphore(news, idx):
            async with semaphore:
                news_text = f"标题: {news.get('title', '')}\n内容: {news.get('content', '')}"
                result = await self.analyze_news_async(news_text, symbol)
                logger.info(f"   ✅ [{idx+1}/{len(news_list)}] 完成")
                return result
        
        # 并发执行所有任务
        tasks = [analyze_with_semaphore(news, i) for i, news in enumerate(news_list)]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # 处理异常
        final_results = []
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                logger.error(f"   ❌ [{i+1}] 分析失败: {result}")
                final_results.append({
                    "error": str(result),
                    "sentiment": "neutral",
                    "confidence": 0.5
                })
            else:
                final_results.append(result)
        
        logger.info(f"✅ [异步] 批量分析完成: {len(final_results)}/{len(news_list)}")
        return final_results
    
    def get_statistics(self) -> Dict:
        """获取使用统计"""
        return {
            # DeepSeek 集成状态
            "deepseek_enabled": self.enabled,
            "fast_model": self.fast_model,
            "deep_model": self.deep_model,
            "analysis_strategy": "hybrid",  # Tavily + DeepSeek
            
            # 基础统计
            "total_requests": self.total_requests,
            "total_tokens": self.total_tokens,
            "total_cost_yuan": round(self.total_cost, 4),
            "average_tokens_per_request": self.total_tokens / max(self.total_requests, 1),
            
            # ✅ 缓存统计
            "cache_stats": self.cache.get_stats(),
            
            # ✅ 监控状态
            "monitor_status": self.monitor.get_status(),
            
            # ✅ P1: 成本控制器状态
            "cost_controller_status": self.cost_controller.get_usage_summary(),
            
            # ✅ P1: 可用模板
            "available_templates": self.template_manager.list_available_templates()
        }
    
    def _extract_json(self, text: str) -> Dict:
        """从文本中提取 JSON（✅ Pydantic 增强版）"""
        import re
        
        # 尝试直接解析
        try:
            data = json.loads(text)
            return self._validate_with_pydantic(data)
        except:
            pass
        
        # 查找 JSON 代码块
        
        # 模式 1: ```json ... ```
        json_pattern = r'```json\s*(.*?)\s*```'
        match = re.search(json_pattern, text, re.DOTALL)
        if match:
            try:
                data = json.loads(match.group(1))
                return self._validate_with_pydantic(data)
            except:
                pass
        
        # 模式 2: ``` ... ``` (无 json 标记)
        code_pattern = r'```\s*(.*?)\s*```'
        match = re.search(code_pattern, text, re.DOTALL)
        if match:
            try:
                data = json.loads(match.group(1))
                return self._validate_with_pydantic(data)
            except:
                pass
        
        # 模式 3: 查找最外层的 {...}
        brace_count = 0
        start_idx = -1
        end_idx = -1
        
        for i, char in enumerate(text):
            if char == '{':
                if brace_count == 0:
                    start_idx = i
                brace_count += 1
            elif char == '}':
                brace_count -= 1
                if brace_count == 0:
                    end_idx = i + 1
                    break
        
        if start_idx != -1 and end_idx != -1:
            json_str = text[start_idx:end_idx]
            try:
                data = json.loads(json_str)
                return self._validate_with_pydantic(data)
            except:
                pass
        
        # 如果所有方法都失败，尝试修复常见的 JSON 错误
        try:
            # 移除可能的注释
            cleaned = re.sub(r'//.*?$', '', text, flags=re.MULTILINE)
            # 替换单引号为双引号
            cleaned = cleaned.replace("'", '"')
            # 移除尾随逗号
            cleaned = re.sub(r',\s*([}\]])', r'\1', cleaned)
            data = json.loads(cleaned)
            return self._validate_with_pydantic(data)
        except:
            pass
        
        # 最后的回退：返回结构化错误信息
        logger.warning(f"⚠️  无法解析 JSON，返回原始文本")
        logger.debug(f"原始响应前500字符: {text[:500]}")
        
        return {
            "raw_response": text[:1000],  # 限制长度
            "parse_error": True,
            "error_message": "无法解析 JSON 格式",
            "sentiment": "neutral",
            "confidence": 0.5
        }
    
    def _validate_with_pydantic(self, data: Dict) -> Dict:
        """
        ✅ 使用 Pydantic 验证和修正数据
        
        Args:
            data: 原始解析的字典
            
        Returns:
            验证后的字典
        """
        try:
            # 判断是新闻分析还是市场分析
            if 'summary' in data and 'sentiment' in data:
                # 新闻分析
                validated = NewsAnalysisResult(**data)
                return validated.dict()
            elif 'overall_trend' in data:
                # 市场分析
                validated = MarketAnalysisResult(**data)
                return validated.dict()
            else:
                # 未知类型，直接返回
                return data
        except Exception as e:
            logger.warning(f"⚠️  Pydantic 验证失败: {e}，返回原始数据")
            return data


# 便利函数
def create_analyzer(api_key: Optional[str] = None) -> DeepSeekAnalyzer:
    """快速创建分析器实例"""
    return DeepSeekAnalyzer(api_key=api_key)
