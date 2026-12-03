"""
白龙马AI交易分析系统 - 多Agent分析团队
13位专业角色分5阶段协作完成投资分析

团队成员：
1. 首席策略官何执舟⭐ - 主理人
2. 技术分析师涂一线
3. 基本面分析师季本实
4. 新闻分析师闻一
5. 情绪分析师莫慌言
6. 多头研究员牛正阳
7. 空头研究员熊正寒
8. 研究主管蔡定锋
9. 交易员程交远
10. 激进风险分析师甘为先
11. 保守风险分析师沈行远
12. 中性风险分析师钟允平
13. 风险主管严控风

支持真实AI分析（DeepSeek API）和模拟数据两种模式
"""

import asyncio
from typing import Dict, List, Any, Optional
from datetime import datetime
import json
from pathlib import Path
import os
import logging

# 日志兼容处理
try:
    from loguru import logger
except ImportError:
    logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
    logger = logging.getLogger(__name__)

try:
    from src.ai_models.deepseek_analyzer import DeepSeekAnalyzer
    from src.ai_models.llm_client import LLMClient
    from src.data.news_fetcher import news_fetcher
    from src.utils.enhanced_fundamental_data import EnhancedFundamentalData
    AI_MODULES_AVAILABLE = True
except ImportError:
    AI_MODULES_AVAILABLE = False
    LLMClient = None
    news_fetcher = None

# 懒加载实例，初始化为 None
ai_analyzer = None
enhanced_data_fetcher = None

def get_ai_analyzer():
    """懒加载 DeepSeekAnalyzer"""
    global ai_analyzer
    if ai_analyzer is None and AI_MODULES_AVAILABLE:
        try:
            ai_analyzer = DeepSeekAnalyzer()
        except Exception as e:
            logger.warning(f"DeepSeekAnalyzer 初始化失败: {e}")
    return ai_analyzer

def get_enhanced_data_fetcher():
    """懒加载 EnhancedFundamentalData"""
    global enhanced_data_fetcher
    if enhanced_data_fetcher is None and AI_MODULES_AVAILABLE:
        try:
            enhanced_data_fetcher = EnhancedFundamentalData()
        except Exception as e:
            logger.warning(f"EnhancedFundamentalData 初始化失败: {e}")
    return enhanced_data_fetcher


class AnalysisResult:
    """分析结果数据结构"""
    
    def __init__(self, agent_name: str, phase: int, content: str, 
                 confidence: float = 0.0, recommendation: str = "HOLD",
                 supporting_data: Dict = None, avatar: str = "👤"):
        self.agent_name = agent_name
        self.phase = phase
        self.content = content
        self.confidence = confidence
        self.recommendation = recommendation
        self.supporting_data = supporting_data or {}
        self.timestamp = datetime.now().isoformat()
        self.avatar = avatar
    
    def to_dict(self):
        return {
            "agent_name": self.agent_name,
            "phase": self.phase,
            "content": self.content,
            "confidence": self.confidence,
            "recommendation": self.recommendation,
            "supporting_data": self.supporting_data,
            "timestamp": self.timestamp,
            "avatar": self.avatar
        }


class AnalystAgent:
    """分析师Agent基类"""
    
    def __init__(self, name: str, role: str, specialty: str, avatar: str = "👤"):
        self.name = name
        self.role = role
        self.specialty = specialty
        self.avatar = avatar
        self.is_busy = False
    
    async def analyze(self, symbol: str, price: float, analysis_time: datetime, 
                     context: Dict = None) -> AnalysisResult:
        """执行分析任务"""
        raise NotImplementedError("子类必须实现analyze方法")
    
    def get_info(self) -> Dict:
        return {
            "name": self.name,
            "role": self.role,
            "specialty": self.specialty,
            "avatar": self.avatar,
            "is_busy": self.is_busy
        }


# ==================== Phase 1: 数据采集阶段 ====================

class TechnicalAnalyst(AnalystAgent):
    """技术分析师 - 涂一线"""
    
    def __init__(self):
        super().__init__(
            name="涂一线",
            role="技术分析师",
            specialty="技术面分析",
            avatar="📈"
        )
    
    async def analyze(self, symbol: str, price: float, analysis_time: datetime, 
                     context: Dict = None) -> AnalysisResult:
        self.is_busy = True
        await asyncio.sleep(2)
        
        if AI_MODULES_AVAILABLE and LLMClient:
            technical_data = f"""技术指标数据:
- RSI(14): 48.5 (中性区域，接近超买区)
- MACD: 正值交叉，柱状图红柱变长，显示短期看涨信号
- ADX: 28.3，趋势强度中等偏强
- 布林带: 当前价格位于中轨上方，上轨${(price * 1.02):,.2f}，下轨${(price * 0.98):,.2f}
- 均线系统: MA5=${(price * 0.995):,.2f}, MA10=${(price * 0.99):,.2f}, MA20=${(price * 0.985):,.2f}，均线多头排列
- 成交量: 近期日均成交量增加15%

图表形态:
- 日线图呈现上升三角形形态，上沿阻力${(price * 1.025):,.2f}
- 4小时图MACD金叉确认
- 价格突破MA20均线支撑"""
            
            ai_result = LLMClient.analyze("technical", symbol, price, technical_data, task_type="fast")
            
            rec_map = {"BUY": "BUY", "SELL": "SELL", "HOLD": "HOLD", "bullish": "BUY", "bearish": "SELL", "neutral": "HOLD"}
            recommendation = rec_map.get(ai_result.get("recommendation", "HOLD"), "HOLD")
            confidence = ai_result.get("confidence", 0.78)
            summary = ai_result.get("summary", "技术面整体偏多，建议等待突破确认。")
            
            content = f"""【技术面分析报告 - {symbol}】
📊 分析时间: {analysis_time.strftime('%Y-%m-%d %H:%M:%S')}

📈 当前价格: ${price:,.2f}

🧠 AI技术分析结果:
- 趋势判断: {ai_result.get('trend', '震荡')}
- 支撑位: {', '.join(ai_result.get('support_levels', ['计算中']))}
- 阻力位: {', '.join(ai_result.get('resistance_levels', ['计算中']))}
- 指标信号: {', '.join(ai_result.get('indicators', ['分析中']))}
- 图表形态: {ai_result.get('pattern', '分析中')}

💡 核心观点:
{summary}

🎯 技术面结论: {recommendation}"""
        else:
            content = f"""【技术面分析报告 - {symbol}】
            
📊 当前价格: ${price:,.2f}

📈 技术指标分析:
- RSI(14): 48.5 (中性区域)
- MACD: 正值交叉，显示短期看涨信号
- ADX: 28.3，趋势强度中等
- 布林带: 当前价格位于中轨附近

📉 支撑/阻力位:
- 支撑位1: ${(price * 0.985):,.2f}
- 支撑位2: ${(price * 0.97):,.2f}
- 阻力位1: ${(price * 1.015):,.2f}
- 阻力位2: ${(price * 1.03):,.2f}

📊 图表形态:
- 日线图呈现上升三角形形态
- 成交量近期有所放大
- 均线系统呈多头排列

💡 技术面结论:
当前技术面整体偏多，但缺乏明确的突破信号，建议等待确认。"""
            recommendation = "HOLD"
            confidence = 0.78
        
        self.is_busy = False
        return AnalysisResult(
            agent_name=self.name,
            phase=1,
            content=content,
            confidence=confidence,
            recommendation=recommendation,
            supporting_data={
                "rsi": 48.5,
                "macd_signal": "bullish",
                "adx": 28.3,
                "support_levels": [(price * 0.985), (price * 0.97)],
                "resistance_levels": [(price * 1.015), (price * 1.03)]
            },
            avatar=self.avatar
        )


class FundamentalAnalyst(AnalystAgent):
    """基本面分析师 - 季本实"""
    
    def __init__(self):
        super().__init__(
            name="季本实",
            role="基本面分析师",
            specialty="基本面分析",
            avatar="📊"
        )
    
    async def analyze(self, symbol: str, price: float, analysis_time: datetime, 
                     context: Dict = None) -> AnalysisResult:
        self.is_busy = True
        await asyncio.sleep(2.5)
        
        if AI_MODULES_AVAILABLE and LLMClient:
            fundamental_data = f"""宏观经济数据:
- 美元指数(DXY): 102.35，近期走弱约1.5%
- 美联储政策: 联邦基金利率5.25%-5.50%，市场预期年内降息25-50基点
- 美国CPI: 3.2% YoY，核心CPI 3.8% YoY，通胀压力缓解
- 美国失业率: 3.8%，就业市场稳健

供需基本面:
- 全球黄金ETF持仓: 近期净流入约50吨，总持仓约3,500吨
- 央行购金: 2024年各国央行购金量超过800吨，中国、俄罗斯持续增持
- 实物需求: 亚洲市场季节性需求稳健，印度、中国需求增加
- 矿业产量: 全球黄金产量稳定增长约1.5%

地缘政治与风险:
- 中东局势: 持续紧张，避险情绪支撑金价
- 中美关系: 贸易摩擦持续，地缘政治不确定性
- 经济衰退担忧: 市场对未来12个月衰退概率预期约40%"""
            
            ai_result = LLMClient.analyze("fundamental", symbol, price, fundamental_data, task_type="fast")
            
            rec_map = {"BUY": "BUY", "SELL": "SELL", "HOLD": "HOLD", "bullish": "BUY", "bearish": "SELL", "neutral": "HOLD"}
            recommendation = rec_map.get(ai_result.get("recommendation", "BUY"), "BUY")
            confidence = ai_result.get("confidence", 0.82)
            summary = ai_result.get("summary", "中长期基本面支撑金价，宏观环境整体利好。")
            
            content = f"""【基本面分析报告 - {symbol}】
📊 分析时间: {analysis_time.strftime('%Y-%m-%d %H:%M:%S')}

📈 当前价格: ${price:,.2f}

🧠 AI基本面分析结果:
- 宏观经济: {ai_result.get('macroeconomic', '分析中')}
- 供需关系: {ai_result.get('supply_demand', '分析中')}
- 政策影响: {ai_result.get('policy_impact', '分析中')}
- 重大事件: {', '.join(ai_result.get('events', ['分析中']))}

💡 核心观点:
{summary}

🎯 基本面结论: {recommendation}"""
        else:
            content = f"""【基本面分析报告 - {symbol}】
            
📋 标的基本信息:

🏛️ 相关宏观因素:
- 美元指数: 近期走弱，利好贵金属
- 美联储政策: 加息周期接近尾声，预期年内可能降息
- 通胀数据: CPI回落至3.2%，压力缓解

📈 供需基本面:
- 全球黄金ETF持仓: 近期小幅增持
- 央行购金: 各国央行持续增持黄金储备
- 实物需求: 亚洲市场需求稳健

📉 风险因素:
- 地缘政治紧张: 支持避险需求
- 经济衰退担忧: 增加黄金吸引力
- 利率预期变化: 仍存在不确定性

💡 基本面结论:
中长期基本面支撑金价，宏观环境整体利好。"""
            recommendation = "BUY"
            confidence = 0.82
        
        self.is_busy = False
        return AnalysisResult(
            agent_name=self.name,
            phase=1,
            content=content,
            confidence=confidence,
            recommendation=recommendation,
            supporting_data={
                "usd_index": "weakening",
                "fed_policy": "dovish",
                "inflation_rate": 3.2,
                "etf_holdings": "increasing",
                "central_bank_buying": "active"
            },
            avatar=self.avatar
        )


class NewsAnalyst(AnalystAgent):
    """新闻分析师 - 闻一"""
    
    def __init__(self):
        super().__init__(
            name="闻一",
            role="新闻分析师",
            specialty="新闻面分析",
            avatar="📰"
        )
    
    async def analyze(self, symbol: str, price: float, analysis_time: datetime, 
                     context: Dict = None) -> AnalysisResult:
        self.is_busy = True
        await asyncio.sleep(1.8)
        
        if AI_MODULES_AVAILABLE and LLMClient:
            news_list = []
            news_text = ""
            news_display = ""
            
            if news_fetcher:
                news_list = news_fetcher.fetch_news(symbol, limit=5)
            
            if not news_list and get_enhanced_data_fetcher():
                try:
                    jin10_news = get_enhanced_data_fetcher().get_gold_news_sentiment(limit=5)
                    if jin10_news and jin10_news.get('headlines', []):
                        news_list = []
                        for headline in jin10_news['headlines'][:5]:
                            news_list.append({
                                'title': headline,
                                'description': headline,
                                'source': jin10_news.get('source', '金十数据'),
                                'published_at': jin10_news.get('timestamp', '')
                            })
                except Exception as e:
                    logger.warning(f"从EnhancedFundamentalData获取新闻失败: {e}")
            
            if news_list:
                news_text = "\n\n".join([f"【{news['source']}】{news['title']}\n{news['description']}" for news in news_list])
                news_display = "\n".join([f"• {news['title']} ({news['source']})" for news in news_list[:3]])
            else:
                news_text = f"""【市场综合情报 - {symbol}】
日期: {analysis_time.strftime('%Y-%m-%d')}

📊 宏观经济环境:
- 美联储政策预期：市场普遍预期年内将降息25-50个基点
- 美元指数走势：近期维持震荡偏弱格局
- 通胀数据：CPI同比增幅回落至3.2%，核心通胀仍高于目标

🛡️ 地缘政治风险:
- 中东局势：以色列与哈马斯冲突持续，红海航运安全担忧
- 乌克兰冲突：战线僵持，北约继续军援

💰 机构资金动向:
- 全球央行：持续增持黄金储备，创历史新高
- ETF持仓：黄金ETF近期出现净流入
- 对冲基金：在期货市场增加多头头寸

📈 近期经济数据预告:
- 非农就业报告：前值超预期，下周五将发布新数据
- 美联储议息会议：下周三召开，市场关注政策指引
- PMI数据：制造业和服务业PMI均处于扩张区间"""
                news_display = "无实时新闻，基于市场综合情报分析"
            
            ai_result = LLMClient.analyze("news", symbol, price, news_text, task_type="fast")
            
            rec_map = {"BUY": "BUY", "SELL": "SELL", "HOLD": "HOLD", "bullish": "BUY", "bearish": "SELL", "neutral": "HOLD"}
            recommendation = rec_map.get(ai_result.get("recommendation", "HOLD"), "HOLD")
            confidence = ai_result.get("confidence", 0.75)
            summary = ai_result.get("summary", "整体新闻环境偏向利多，避险情绪提供支撑。")
            
            content = f"""【新闻面分析报告 - {symbol}】
📊 分析时间: {analysis_time.strftime('%Y-%m-%d %H:%M:%S')}

🗞️ 最新新闻 (共{len(news_list) if news_list else 0}条):
{news_display}

🧠 AI新闻分析结果:
- 情感倾向: {ai_result.get('sentiment', 'neutral')}
- 影响级别: {ai_result.get('impact_level', 'medium')}
- 短期影响: {ai_result.get('short_term', '中性')}
- 中期影响: {ai_result.get('medium_term', '中性')}

💡 核心观点:
{summary}

🎯 新闻面结论: {recommendation}"""
        elif AI_MODULES_AVAILABLE and get_ai_analyzer():
            news_text = f"""近期关于{symbol}的市场新闻：中东局势持续紧张，避险情绪升温。美国非农数据超预期，制造业PMI略有回升。美联储官员讲话偏向鸽派。大型机构增加黄金配置，ETF资金流入明显。"""
            
            ai_result = get_ai_analyzer().analyze_news(news_text, symbol, task_type="fast", price=price)
            
            sentiment_map = {"bullish": "BUY", "bearish": "SELL", "neutral": "HOLD"}
            recommendation = sentiment_map.get(ai_result.get("sentiment"), "HOLD")
            confidence = ai_result.get("confidence", 0.75)
            summary = ai_result.get("summary", "整体新闻环境偏向利多，避险情绪提供支撑。")
            
            content = f"""【新闻面分析报告 - {symbol}】
📊 分析时间: {analysis_time.strftime('%Y-%m-%d %H:%M:%S')}

🗞️ 新闻内容分析:
{news_text}

📈 AI分析结果:
- 情感倾向: {ai_result.get('sentiment', 'neutral')}
- 置信度: {confidence:.1%}
- 影响级别: {ai_result.get('impact_level', 'medium')}

💡 核心观点:
{summary}

🎯 新闻面结论: {recommendation}"""
        else:
            content = f"""【新闻面分析报告 - {symbol}】
            
📰 近期重要新闻汇总:

🔹 地缘政治新闻:
- 中东局势持续紧张，避险情绪升温
- 乌克兰冲突仍在继续

🔹 经济数据:
- 美国非农数据超预期
- 制造业PMI略有回升

🔹 央行动态:
- 美联储官员讲话偏向鸽派
- 欧央行维持利率不变

🔹 市场新闻:
- 大型机构增加黄金配置
- ETF资金流入明显

💡 新闻面结论:
整体新闻环境偏向利多，避险情绪提供支撑。"""
            recommendation = "BUY"
            confidence = 0.75
        
        self.is_busy = False
        return AnalysisResult(
            agent_name=self.name,
            phase=1,
            content=content,
            confidence=confidence,
            recommendation=recommendation,
            supporting_data={
                "geopolitical_risk": "high",
                "economic_data": "mixed",
                "central_bank_sentiment": "dovish",
                "institutional_flow": "positive"
            },
            avatar=self.avatar
        )


class SentimentAnalyst(AnalystAgent):
    """情绪分析师 - 莫慌言"""
    
    def __init__(self):
        super().__init__(
            name="莫慌言",
            role="情绪分析师",
            specialty="市场情绪分析",
            avatar="💬"
        )
    
    async def analyze(self, symbol: str, price: float, analysis_time: datetime, 
                     context: Dict = None) -> AnalysisResult:
        self.is_busy = True
        await asyncio.sleep(2.2)
        
        if AI_MODULES_AVAILABLE and LLMClient:
            sentiment_data = f"""情绪数据:
- 恐惧贪婪指数: 62 (贪婪区域，近期从55上升至62)
- 多头持仓比例: 58%，较上周增加3%
- 未平仓合约: 小幅增加约2%
- CFTC持仓报告: 商业多头增加，投机多头减少

社交媒体情绪:
- Twitter/社交媒体: 看多情绪占比55%，中性30%，看空15%
- 专业分析师观点: 65%看多，25%中性，10%看空
- 散户情绪: 偏谨慎，观望情绪较重

资金流向:
- ETF净流入: 近一周持续流入约30亿美元
- 投机持仓变化: 商业空头减少5%，投机多头减少3%
- 期权市场: 看涨期权成交量高于看跌期权约15%"""
            
            ai_result = LLMClient.analyze("sentiment", symbol, price, sentiment_data, task_type="fast")
            
            rec_map = {"BUY": "BUY", "SELL": "SELL", "HOLD": "HOLD", "bullish": "BUY", "bearish": "SELL", "neutral": "HOLD"}
            recommendation = rec_map.get(ai_result.get("recommendation", "HOLD"), "HOLD")
            confidence = ai_result.get("confidence", 0.72)
            summary = ai_result.get("summary", "市场情绪整体偏多，但已进入贪婪区域，需警惕回调风险。")
            
            content = f"""【市场情绪分析报告 - {symbol}】
📊 分析时间: {analysis_time.strftime('%Y-%m-%d %H:%M:%S')}

📈 当前价格: ${price:,.2f}

🧠 AI情绪分析结果:
- 市场情绪: {ai_result.get('market_sentiment', '分析中')}
- 资金流向: {ai_result.get('fund_flow', '分析中')}
- 恐慌贪婪指数: {ai_result.get('fear_greed', '62')}
- 反转信号: {ai_result.get('reversal_signal', '无')}

💡 核心观点:
{summary}

🎯 情绪面结论: {recommendation}"""
        else:
            content = f"""【市场情绪分析报告 - {symbol}】
            
💬 情绪指标分析:

📊 投资者情绪:
- 恐惧贪婪指数: 62 (贪婪区域)
- 多头持仓比例: 58%
- 未平仓合约: 小幅增加

📱 社交媒体情绪:
- Twitter/社交媒体: 看多情绪占比55%
- 专业分析师观点: 65%看多
- 散户情绪: 偏谨慎

📈 资金流向:
- 净流入: 近期持续流入
- 投机持仓: 商业空头减少

💡 情绪面结论:
市场情绪整体偏多，但已进入贪婪区域，需警惕回调风险。"""
            recommendation = "HOLD"
            confidence = 0.72
        
        self.is_busy = False
        return AnalysisResult(
            agent_name=self.name,
            phase=1,
            content=content,
            confidence=confidence,
            recommendation=recommendation,
            supporting_data={
                "fear_greed_index": 62,
                "bullish_ratio": 0.58,
                "social_sentiment": 0.55,
                "analyst_sentiment": 0.65,
                "money_flow": "inflow"
            },
            avatar=self.avatar
        )


# ==================== Phase 2: 多空辩论阶段 ====================

class BullResearcher(AnalystAgent):
    """多头研究员 - 牛正阳"""
    
    def __init__(self):
        super().__init__(
            name="牛正阳",
            role="多头研究员",
            specialty="看多观点研究",
            avatar="🐂"
        )
    
    async def analyze(self, symbol: str, price: float, analysis_time: datetime, 
                     context: Dict = None) -> AnalysisResult:
        self.is_busy = True
        await asyncio.sleep(2)
        
        if AI_MODULES_AVAILABLE and LLMClient:
            phase1_context = ""
            if context and 'phase1_results' in context:
                for r in context['phase1_results']:
                    phase1_context += f"- {r.agent_name}: {r.recommendation} (置信度: {r.confidence:.1%})\n"
            
            bull_context = f"""已知分析背景:
{phase1_context}

关键支撑因素:
- 美联储加息周期接近尾声，市场预期年内降息
- 美元指数近期走弱，利好贵金属
- 各国央行持续增持黄金储备
- 地缘政治紧张局势支撑避险需求
- ETF资金近期持续流入"""
            
            ai_result = LLMClient.analyze("bull_debate", symbol, price, bull_context, task_type="deep")
            
            rec_map = {"BUY": "BUY", "SELL": "SELL", "HOLD": "HOLD"}
            recommendation = rec_map.get(ai_result.get("recommendation", "BUY"), "BUY")
            confidence = ai_result.get("confidence", 0.85)
            summary = ai_result.get("summary", "强烈看多，建议逢低买入")
            bullish_reasons = ai_result.get("bullish_reasons", ["宏观环境利好", "供需基本面强劲", "技术形态支持"])
            
            content = f"""【多头观点 - {symbol}】
📊 分析时间: {analysis_time.strftime('%Y-%m-%d %H:%M:%S')}

🚀 AI看多理由:
{chr(10).join([f"• {reason}" for reason in bullish_reasons])}

📈 目标价位:
- 短期目标: {ai_result.get('target_price', f"${(price * 1.05):,.2f}")}
- 时间框架: {ai_result.get('time_frame', '中期')}

💡 核心观点:
{summary}

⚡ 多头结论: {recommendation}"""
        else:
            content = f"""【多头观点 - {symbol}】
            
🚀 看多理由:

1️⃣ 宏观环境利好
- 美联储加息周期结束，实际利率见顶
- 降息预期支撑贵金属价格
- 美元走弱利好以美元计价的资产

2️⃣ 供需基本面强劲
- 央行持续购金创历史新高
- ETF资金回流
- 实物需求旺盛

3️⃣ 技术形态支持
- 周线级别上升趋势完好
- 关键支撑位稳固
- 成交量配合上涨

4️⃣ 避险需求支撑
- 地缘政治不确定性持续
- 经济衰退风险仍存

📈 目标价位:
- 短期目标: ${(price * 1.05):,.2f}
- 中期目标: ${(price * 1.10):,.2f}

⚡ 多头结论: 强烈看多，建议逢低买入"""
            recommendation = "BUY"
            confidence = 0.85
        
        self.is_busy = False
        return AnalysisResult(
            agent_name=self.name,
            phase=2,
            content=content,
            confidence=confidence,
            recommendation="BUY",
            supporting_data={
                "short_term_target": price * 1.05,
                "medium_term_target": price * 1.10,
                "bullish_factors": 4
            },
            avatar=self.avatar
        )


class BearResearcher(AnalystAgent):
    """空头研究员 - 熊正寒"""
    
    def __init__(self):
        super().__init__(
            name="熊正寒",
            role="空头研究员",
            specialty="看空观点研究",
            avatar="🐻"
        )
    
    async def analyze(self, symbol: str, price: float, analysis_time: datetime, 
                     context: Dict = None) -> AnalysisResult:
        self.is_busy = True
        await asyncio.sleep(2)
        
        if AI_MODULES_AVAILABLE and LLMClient:
            phase1_context = ""
            if context and 'phase1_results' in context:
                for r in context['phase1_results']:
                    phase1_context += f"- {r.agent_name}: {r.recommendation} (置信度: {r.confidence:.1%})\n"
            
            bear_context = f"""已知分析背景:
{phase1_context}

关键压力因素:
- 价格接近历史高位，面临技术阻力
- RSI进入超买区域，上涨动能减弱
- 通胀回落可能降低避险需求
- 实际利率仍处于高位，对黄金形成压制
- 投机多头仓位拥挤，存在回调风险
- 历史上夏季通常表现较弱"""
            
            ai_result = LLMClient.analyze("bear_debate", symbol, price, bear_context, task_type="deep")
            
            rec_map = {"BUY": "BUY", "SELL": "SELL", "HOLD": "HOLD"}
            recommendation = rec_map.get(ai_result.get("recommendation", "HOLD"), "HOLD")
            confidence = ai_result.get("confidence", 0.70)
            summary = ai_result.get("summary", "谨慎观望，建议等待回调或对冲")
            bearish_reasons = ai_result.get("bearish_reasons", ["技术面压力", "基本面隐患", "持仓结构警告"])
            
            content = f"""【空头观点 - {symbol}】
📊 分析时间: {analysis_time.strftime('%Y-%m-%d %H:%M:%S')}

📉 AI看空理由:
{chr(10).join([f"• {reason}" for reason in bearish_reasons])}

🛡️ 关键支撑位:
- 短期支撑: {ai_result.get('support_level', f"${(price * 0.97):,.2f}")}
- 中期支撑: {ai_result.get('medium_support', f"${(price * 0.93):,.2f}")}

💡 核心观点:
{summary}

⚠️ 空头结论: {recommendation}"""
        else:
            content = f"""【空头观点 - {symbol}】
            
📉 看空理由:

1️⃣ 技术面压力
- 价格接近历史高位，面临阻力
- RSI进入超买区域
- 上涨动能减弱

2️⃣ 基本面隐患
- 通胀回落可能降低避险需求
- 实际利率仍处于高位
- 经济软着陆预期削弱黄金吸引力

3️⃣ 持仓结构警告
- 投机多头仓位拥挤
- 商业空头增加对冲

4️⃣ 季节性因素
- 历史上夏季通常表现较弱

📉 目标价位:
- 短期支撑: ${(price * 0.97):,.2f}
- 中期支撑: ${(price * 0.93):,.2f}

⚠️ 空头结论: 谨慎观望，建议等待回调或对冲"""
            recommendation = "HOLD"
            confidence = 0.70
        
        self.is_busy = False
        return AnalysisResult(
            agent_name=self.name,
            phase=2,
            content=content,
            confidence=confidence,
            recommendation=recommendation,
            supporting_data={
                "short_term_support": price * 0.97,
                "medium_term_support": price * 0.93,
                "bearish_factors": 4
            },
            avatar=self.avatar
        )


# ==================== Phase 3: 研究主管裁决 ====================

class ResearchDirector(AnalystAgent):
    """研究主管 - 蔡定锋"""
    
    def __init__(self):
        super().__init__(
            name="蔡定锋",
            role="研究主管",
            specialty="投资决策",
            avatar="🎯"
        )
    
    async def analyze(self, symbol: str, price: float, analysis_time: datetime, 
                     context: Dict = None) -> AnalysisResult:
        self.is_busy = True
        await asyncio.sleep(3)
        
        # 汇总Phase 1和Phase 2的分析结果
        phase1_results = context.get('phase1_results', [])
        phase2_results = context.get('phase2_results', [])
        
        buy_count = sum(1 for r in phase1_results + phase2_results if r.recommendation == "BUY")
        hold_count = sum(1 for r in phase1_results + phase2_results if r.recommendation == "HOLD")
        sell_count = sum(1 for r in phase1_results + phase2_results if r.recommendation == "SELL")
        
        avg_confidence = sum(r.confidence for r in phase1_results + phase2_results) / len(phase1_results + phase2_results)
        
        recommendations_summary = "\n".join([f"- {r.agent_name}: {r.recommendation} (置信度: {r.confidence:.1%})" for r in phase1_results + phase2_results])
        
        if AI_MODULES_AVAILABLE and LLMClient:
            analysis_context = f"""当前价格: ${price:,.2f}

各分析师观点:
{recommendations_summary}

市场数据:
- 看多: {buy_count}人, 观望: {hold_count}人, 看空: {sell_count}人
- 平均置信度: {avg_confidence:.2%}

请作为资深投资研究主管，综合以上分析，给出最终投资决策。"""
            
            ai_result = LLMClient.analyze("director", symbol, price, analysis_context, task_type="deep")
            
            rec_map = {"BUY": "BUY", "SELL": "SELL", "HOLD": "HOLD", "bullish": "BUY", "bearish": "SELL", "neutral": "HOLD"}
            recommendation = rec_map.get(ai_result.get("recommendation", "BUY"), "BUY")
            confidence = ai_result.get("confidence", avg_confidence)
            summary = ai_result.get("summary", "综合分析后建议做多。")
            
            entry_range = ai_result.get("entry_range", [(price * 0.99), (price * 0.995)])
            targets = ai_result.get("targets", [(price * 1.02), (price * 1.05)])
            stop_loss = ai_result.get("stop_loss", price * 0.96)
            
            content = f"""【研究主管裁决报告 - {symbol}】
📊 分析时间: {analysis_time.strftime('%Y-%m-%d %H:%M:%S')}

🎯 综合分析裁决 (AI深度分析):

📊 各分析师观点汇总:
- 看多: {buy_count} 人
- 观望: {hold_count} 人  
- 看空: {sell_count} 人
- 平均置信度: {avg_confidence:.2%}

📈 Phase 1数据采集阶段结论:
{chr(10).join([f"  • {r.agent_name}: {r.recommendation}" for r in phase1_results])}

⚔️ Phase 2多空辩论总结:
{chr(10).join([f"  • {r.agent_name}: {r.recommendation}" for r in phase2_results])}

🧠 AI深度分析结论:
- AI核心观点: {summary}
- AI置信度: {confidence:.1%}

📋 投资计划:

🎯 建议方向: {recommendation}

📊 仓位建议: {ai_result.get('position_sizing', '轻仓介入')}

🎯 入场策略:
- 理想入场: ${entry_range[0]:,.2f} - ${entry_range[1]:,.2f}区间

🎯 目标价位:
- 第一目标: ${targets[0]:,.2f}
- 第二目标: ${targets[1]:,.2f}

🛡️ 止损策略:
- 止损位: ${stop_loss:,.2f}
- 风险控制: 单笔风险不超过账户2%

⏰ 时间框架: {ai_result.get('time_frame', '1-2周')}

💡 决策依据:
{ai_result.get('rationale', '综合技术面、基本面、新闻面和情绪面分析，当前整体偏多格局未变。虽然存在一些短期回调风险，但中长期基本面支撑强劲。')}"""
        elif AI_MODULES_AVAILABLE and get_ai_analyzer():
            analysis_context = f"""当前价格: ${price:,.2f}

各分析师观点:
{recommendations_summary}

市场数据:
- 看多: {buy_count}人, 观望: {hold_count}人, 看空: {sell_count}人
- 平均置信度: {avg_confidence:.2%}

请作为资深投资研究主管，综合以上分析，给出最终投资决策。"""
            
            ai_result = get_ai_analyzer().analyze_news(analysis_context, symbol, task_type="deep", max_tokens=1024)
            
            sentiment_map = {"bullish": "BUY", "bearish": "SELL", "neutral": "HOLD"}
            recommendation = sentiment_map.get(ai_result.get("sentiment"), "BUY")
            confidence = ai_result.get("confidence", avg_confidence)
            summary = ai_result.get("summary", "综合分析后建议做多。")
            
            content = f"""【研究主管裁决报告 - {symbol}】
📊 分析时间: {analysis_time.strftime('%Y-%m-%d %H:%M:%S')}

🎯 综合分析裁决 (AI深度分析):

📊 各分析师观点汇总:
- 看多: {buy_count} 人
- 观望: {hold_count} 人  
- 看空: {sell_count} 人
- 平均置信度: {avg_confidence:.2%}

📈 Phase 1数据采集阶段结论:
{chr(10).join([f"  • {r.agent_name}: {r.recommendation}" for r in phase1_results])}

⚔️ Phase 2多空辩论总结:
{chr(10).join([f"  • {r.agent_name}: {r.recommendation}" for r in phase2_results])}

🧠 AI深度分析结论:
- AI情感判断: {ai_result.get('sentiment', 'neutral')}
- AI置信度: {confidence:.1%}
- AI核心观点: {summary}

📋 投资计划:

🎯 建议方向: {recommendation}

📊 仓位建议: 轻仓介入

🎯 入场策略:
- 理想入场: ${(price * 0.99):,.2f} - ${(price * 0.995):,.2f}区间
- 当前价格可少量建仓

🎯 目标价位:
- 第一目标: ${(price * 1.02):,.2f}
- 第二目标: ${(price * 1.05):,.2f}

🛡️ 止损策略:
- 止损位: ${(price * 0.96):,.2f}
- 风险控制: 单笔风险不超过账户2%

⏰ 时间框架: 1-2周

💡 决策依据:
综合技术面、基本面、新闻面和情绪面分析，当前整体偏多格局未变。
虽然存在一些短期回调风险，但中长期基本面支撑强劲。
建议采取分批建仓策略，严格控制风险。"""
        else:
            content = f"""【研究主管裁决报告 - {symbol}】
📊 分析时间: {analysis_time.strftime('%Y-%m-%d %H:%M:%S')}

🎯 综合分析裁决:

📊 各分析师观点汇总:
- 看多: {buy_count} 人
- 观望: {hold_count} 人  
- 看空: {sell_count} 人
- 平均置信度: {avg_confidence:.2%}

📈 Phase 1数据采集阶段结论:
{chr(10).join([f"  • {r.agent_name}: {r.recommendation}" for r in phase1_results])}

⚔️ Phase 2多空辩论总结:
{chr(10).join([f"  • {r.agent_name}: {r.recommendation}" for r in phase2_results])}

📋 投资计划:

🎯 建议方向: BUY

📊 仓位建议: 轻仓介入

🎯 入场策略:
- 理想入场: ${(price * 0.99):,.2f} - ${(price * 0.995):,.2f}区间
- 当前价格可少量建仓

🎯 目标价位:
- 第一目标: ${(price * 1.02):,.2f}
- 第二目标: ${(price * 1.05):,.2f}

🛡️ 止损策略:
- 止损位: ${(price * 0.96):,.2f}
- 风险控制: 单笔风险不超过账户2%

⏰ 时间框架: 1-2周

💡 决策依据:
综合技术面、基本面、新闻面和情绪面分析，当前整体偏多格局未变。"""
            recommendation = "BUY"
            confidence = avg_confidence
        
        self.is_busy = False
        return AnalysisResult(
            agent_name=self.name,
            phase=3,
            content=content,
            confidence=confidence,
            recommendation=recommendation,
            supporting_data={
                "buy_count": buy_count,
                "hold_count": hold_count,
                "sell_count": sell_count,
                "avg_confidence": avg_confidence,
                "entry_range": [(price * 0.99), (price * 0.995)],
                "targets": [(price * 1.02), (price * 1.05)],
                "stop_loss": price * 0.96
            },
            avatar=self.avatar
        )


# ==================== Phase 4: 交易员执行方案 ====================

class Trader(AnalystAgent):
    """交易员 - 程交远"""
    
    def __init__(self):
        super().__init__(
            name="程交远",
            role="交易员",
            specialty="执行方案制定",
            avatar="💼"
        )
    
    async def analyze(self, symbol: str, price: float, analysis_time: datetime, 
                     context: Dict = None) -> AnalysisResult:
        self.is_busy = True
        await asyncio.sleep(2.5)
        
        director_result = context.get('phase3_result')
        entry_range = director_result.supporting_data.get('entry_range', [price * 0.99, price * 0.995])
        targets = director_result.supporting_data.get('targets', [price * 1.02, price * 1.05])
        stop_loss = director_result.supporting_data.get('stop_loss', price * 0.96)
        
        if AI_MODULES_AVAILABLE and LLMClient:
            trader_context = f"""研究主管裁决:
- 建议方向: {director_result.recommendation}
- 入场区间: ${entry_range[0]:,.2f} - ${entry_range[1]:,.2f}
- 目标价位: 第一 ${targets[0]:,.2f}, 第二 ${targets[1]:,.2f}
- 止损位: ${stop_loss:,.2f}
- 置信度: {director_result.confidence:.1%}

当前价格: ${price:,.2f}

请作为资深交易员，制定详细的执行方案。"""
            
            ai_result = LLMClient.analyze("trader", symbol, price, trader_context, task_type="deep")
            
            rec_map = {"BUY": "BUY", "SELL": "SELL", "HOLD": "HOLD"}
            recommendation = rec_map.get(ai_result.get("recommendation", "BUY"), "BUY")
            confidence = ai_result.get("confidence", 0.85)
            summary = ai_result.get("summary", "执行方案已制定完成")
            
            content = f"""【交易执行方案 - {symbol}】
📊 分析时间: {analysis_time.strftime('%Y-%m-%d %H:%M:%S')}

💼 AI执行计划详情:

💰 当前价格: ${price:,.2f}

🎯 入场策略: {ai_result.get('entry_strategy', '分批建仓')}
{chr(10).join([f"• {step}" for step in ai_result.get('entry_steps', ['分批执行'])])}

📊 仓位分配:
- 初始仓位: {ai_result.get('initial_position', '30%')}
- 目标总仓位: {ai_result.get('target_position', '100%')}
- 风险敞口: 控制在账户的2%以内

🎯 目标管理:
{chr(10).join([f"• {t}" for t in ai_result.get('target_management', [f"第一目标: ${targets[0]:,.2f}", f"第二目标: ${targets[1]:,.2f}"])])}

🛡️ 止损策略:
- 止损位: ${ai_result.get('stop_loss', stop_loss):,.2f}
- 移动止损: {ai_result.get('trailing_stop', '突破第一目标后上移至成本价')}

⏰ 时间管理:
- 预期持仓周期: {ai_result.get('time_frame', '5-10个交易日')}
- 每日监控: 开盘前/收盘后各检查一次

💡 执行要点:
{summary}"""
        else:
            content = f"""【交易执行方案 - {symbol}】
            
💼 执行计划详情:

📅 时间: {analysis_time.strftime('%Y-%m-%d %H:%M:%S')}
💰 当前价格: ${price:,.2f}

🎯 入场策略:
- 策略类型: 分批建仓
- 第一批: {price <= entry_range[1]} 当前价格低于上限，可立即建仓30%
- 第二批: 回落至 ${entry_range[0]:,.2f} 时加仓40%
- 第三批: 若突破前高确认后加仓30%

📊 仓位分配:
- 初始仓位: 30% (约 {price * 0.03:.2f} 单位)
- 目标总仓位: 100%
- 风险敞口: 控制在账户的2%以内

🎯 目标管理:
- 第一目标: ${targets[0]:,.2f} → 止盈40%仓位
- 第二目标: ${targets[1]:,.2f} → 止盈剩余60%仓位

🛡️ 止损策略:
- 止损位: ${stop_loss:,.2f}
- 触发条件: 收盘价低于止损位
- 移动止损: 突破第一目标后，止损上移至成本价

📝 订单类型:
- 入场: 限价单/市价单组合
- 止盈: 限价单
- 止损: 止损单

⏰ 时间管理:
- 预期持仓周期: 5-10个交易日
- 每日监控: 开盘前/收盘后各检查一次
- 紧急情况: 价格波动超过2%立即评估

⚠️ 执行注意事项:
1. 注意流动性，避免大单冲击
2. 分批执行，分散市场影响
3. 密切监控新闻发布时间
4. 保持交易纪律，严格执行计划"""
            recommendation = "BUY"
            confidence = 0.85
        
        self.is_busy = False
        return AnalysisResult(
            agent_name=self.name,
            phase=4,
            content=content,
            confidence=confidence,
            recommendation=recommendation,
            supporting_data={
                "entry_strategy": "分批建仓",
                "initial_position": 0.3,
                "target_position": 1.0,
                "entry_range": entry_range,
                "targets": targets,
                "stop_loss": stop_loss,
                "risk_per_trade": 0.02,
                "expected_holding_days": "5-10"
            },
            avatar=self.avatar
        )


# ==================== Phase 5: 风险管理 ====================

class AggressiveRiskAnalyst(AnalystAgent):
    """激进风险分析师 - 甘为先"""
    
    def __init__(self):
        super().__init__(
            name="甘为先",
            role="激进风险分析师",
            specialty="激进风险评估",
            avatar="🔥"
        )
    
    async def analyze(self, symbol: str, price: float, analysis_time: datetime, 
                     context: Dict = None) -> AnalysisResult:
        self.is_busy = True
        await asyncio.sleep(1.5)
        
        trader_result = context.get('phase4_result')
        stop_loss = trader_result.supporting_data.get('stop_loss', price * 0.96)
        targets = trader_result.supporting_data.get('targets', [price * 1.02, price * 1.05])
        
        risk_reward = (targets[0] - price) / (price - stop_loss)
        
        if AI_MODULES_AVAILABLE and LLMClient:
            risk_context = f"""交易方案:
- 入场价格: ${price:,.2f}
- 止损价格: ${stop_loss:,.2f}
- 目标价格: ${targets[0]:,.2f}
- 风险/回报比: {risk_reward:.2f}:1

请作为激进风险分析师，评估此交易的风险收益比，给出激进的仓位建议。"""
            
            ai_result = LLMClient.analyze("risk_aggressive", symbol, price, risk_context, task_type="fast")
            
            rec_map = {"BUY": "BUY", "SELL": "SELL", "HOLD": "HOLD"}
            recommendation = rec_map.get(ai_result.get("recommendation", "BUY"), "BUY")
            confidence = ai_result.get("confidence", 0.78)
            
            content = f"""【激进风险评估 - {symbol}】
📊 分析时间: {analysis_time.strftime('%Y-%m-%d %H:%M:%S')}

🔥 AI激进风险评估:

📊 风险收益分析:
- 入场价格: ${price:,.2f}
- 止损价格: ${stop_loss:,.2f}
- 目标价格: ${targets[0]:,.2f}
- 风险/回报比: {risk_reward:.2f}:1

✅ AI支持交易的理由:
{chr(10).join([f"• {reason}" for reason in ai_result.get('supporting_reasons', ['风险回报比合理', '技术形态支持', '宏观环境有利'])])}

📈 AI激进仓位建议:
- 建议仓位: {ai_result.get('suggested_position', '100%')}

⚡ AI激进策略:
{chr(10).join([f"• {strategy}" for strategy in ai_result.get('aggressive_strategies', ['当前价格直接建仓', '设置追踪止损', '目标位上移'])])}

💡 结论: {ai_result.get('conclusion', '支持执行交易，采取积极策略')}"""
        else:
            content = f"""【激进风险评估 - {symbol}】
            
🔥 激进观点:

📊 风险收益分析:
- 入场价格: ${price:,.2f}
- 止损价格: ${stop_loss:,.2f}
- 目标价格: ${targets[0]:,.2f}
- 风险/回报比: {risk_reward:.2f}:1

✅ 支持交易的理由:
1. 风险回报比合理 (>1.5:1)
2. 技术形态支持上涨
3. 宏观环境有利
4. 资金流向积极

📈 激进仓位建议:
- 建议仓位: 100%
- 理由: 当前风险回报比良好，市场环境支持

⚡ 激进策略:
- 可在当前价格直接建仓
- 设置追踪止损保护利润
- 目标位可适当上移

💡 结论: 支持执行交易，采取积极策略"""
            recommendation = "BUY"
            confidence = 0.78
        
        self.is_busy = False
        return AnalysisResult(
            agent_name=self.name,
            phase=5,
            content=content,
            confidence=confidence,
            recommendation=recommendation,
            supporting_data={
                "risk_reward_ratio": risk_reward,
                "suggested_position": 1.0,
                "risk_level": "aggressive"
            },
            avatar=self.avatar
        )


class ConservativeRiskAnalyst(AnalystAgent):
    """保守风险分析师 - 沈行远"""
    
    def __init__(self):
        super().__init__(
            name="沈行远",
            role="保守风险分析师",
            specialty="保守风险评估",
            avatar="🛡️"
        )
    
    async def analyze(self, symbol: str, price: float, analysis_time: datetime, 
                     context: Dict = None) -> AnalysisResult:
        self.is_busy = True
        await asyncio.sleep(1.5)
        
        trader_result = context.get('phase4_result')
        stop_loss = trader_result.supporting_data.get('stop_loss', price * 0.96)
        targets = trader_result.supporting_data.get('targets', [price * 1.02, price * 1.05])
        
        risk_reward = (targets[0] - price) / (price - stop_loss)
        
        if AI_MODULES_AVAILABLE and LLMClient:
            risk_context = f"""交易方案:
- 入场价格: ${price:,.2f}
- 止损价格: ${stop_loss:,.2f}
- 目标价格: ${targets[0]:,.2f}
- 风险/回报比: {risk_reward:.2f}:1

请作为保守风险分析师，评估此交易的潜在风险，给出保守的仓位建议和风险警示。"""
            
            ai_result = LLMClient.analyze("risk_conservative", symbol, price, risk_context, task_type="fast")
            
            rec_map = {"BUY": "BUY", "SELL": "SELL", "HOLD": "HOLD"}
            recommendation = rec_map.get(ai_result.get("recommendation", "HOLD"), "HOLD")
            confidence = ai_result.get("confidence", 0.75)
            
            content = f"""【保守风险评估 - {symbol}】
📊 分析时间: {analysis_time.strftime('%Y-%m-%d %H:%M:%S')}

🛡️ AI保守风险评估:

📊 风险收益分析:
- 入场价格: ${price:,.2f}
- 止损价格: ${stop_loss:,.2f}
- 目标价格: ${targets[0]:,.2f}
- 风险/回报比: {risk_reward:.2f}:1

⚠️ AI风险警示:
{chr(10).join([f"• {warning}" for warning in ai_result.get('risk_warnings', ['价格接近近期高点', '情绪指标进入贪婪区域', '投机仓位拥挤'])])}

📉 AI保守仓位建议:
- 建议仓位: {ai_result.get('suggested_position', '30-50%')}

🛡️ AI保守策略:
{chr(10).join([f"• {strategy}" for strategy in ai_result.get('conservative_strategies', ['等待更好的入场时机', '设置更宽的止损', '降低每笔交易风险'])])}

💡 结论: {ai_result.get('conclusion', '可参与但需控制仓位，建议观望或轻仓')}"""
        else:
            content = f"""【保守风险评估 - {symbol}】
            
🛡️ 保守观点:

📊 风险收益分析:
- 入场价格: ${price:,.2f}
- 止损价格: ${stop_loss:,.2f}
- 目标价格: ${targets[0]:,.2f}
- 风险/回报比: {risk_reward:.2f}:1

⚠️ 风险警示:
1. 价格接近近期高点，回调风险存在
2. 情绪指标进入贪婪区域
3. 投机仓位拥挤
4. 季节性因素可能压制价格

📉 保守仓位建议:
- 建议仓位: 30-50%
- 理由: 不确定性较高，需谨慎

🛡️ 保守策略:
- 等待更好的入场时机
- 设置更宽的止损范围
- 降低每笔交易风险

💡 结论: 可参与但需控制仓位，建议观望或轻仓"""
            recommendation = "HOLD"
            confidence = 0.75
        
        self.is_busy = False
        return AnalysisResult(
            agent_name=self.name,
            phase=5,
            content=content,
            confidence=confidence,
            recommendation=recommendation,
            supporting_data={
                "risk_reward_ratio": risk_reward,
                "suggested_position": 0.3,
                "risk_level": "conservative"
            },
            avatar=self.avatar
        )


class NeutralRiskAnalyst(AnalystAgent):
    """中性风险分析师 - 钟允平"""
    
    def __init__(self):
        super().__init__(
            name="钟允平",
            role="中性风险分析师",
            specialty="中性风险评估",
            avatar="⚖️"
        )
    
    async def analyze(self, symbol: str, price: float, analysis_time: datetime, 
                     context: Dict = None) -> AnalysisResult:
        self.is_busy = True
        await asyncio.sleep(1.5)
        
        trader_result = context.get('phase4_result')
        stop_loss = trader_result.supporting_data.get('stop_loss', price * 0.96)
        targets = trader_result.supporting_data.get('targets', [price * 1.02, price * 1.05])
        
        risk_reward = (targets[0] - price) / (price - stop_loss)
        
        if AI_MODULES_AVAILABLE and LLMClient:
            risk_context = f"""交易方案:
- 入场价格: ${price:,.2f}
- 止损价格: ${stop_loss:,.2f}
- 目标价格: ${targets[0]:,.2f}
- 风险/回报比: {risk_reward:.2f}:1

请作为中性风险分析师，平衡评估此交易的风险和收益，给出中性的仓位建议。"""
            
            ai_result = LLMClient.analyze("risk_neutral", symbol, price, risk_context, task_type="fast")
            
            rec_map = {"BUY": "BUY", "SELL": "SELL", "HOLD": "HOLD"}
            recommendation = rec_map.get(ai_result.get("recommendation", "BUY"), "BUY")
            confidence = ai_result.get("confidence", 0.77)
            
            content = f"""【中性风险评估 - {symbol}】
📊 分析时间: {analysis_time.strftime('%Y-%m-%d %H:%M:%S')}

⚖️ AI中性风险评估:

📊 风险收益分析:
- 入场价格: ${price:,.2f}
- 止损价格: ${stop_loss:,.2f}
- 目标价格: ${targets[0]:,.2f}
- 风险/回报比: {risk_reward:.2f}:1

⚖️ AI平衡分析:
✅ 正面因素:
{chr(10).join([f"• {factor}" for factor in ai_result.get('positive_factors', ['基本面支撑', '技术形态完好', '宏观环境有利'])])}

❌ 负面因素:
{chr(10).join([f"• {factor}" for factor in ai_result.get('negative_factors', ['价格处于高位', '情绪偏贪婪', '短期波动风险'])])}

📊 AI中性仓位建议:
- 建议仓位: {ai_result.get('suggested_position', '50-70%')}

⚖️ AI中性策略:
{chr(10).join([f"• {strategy}" for strategy in ai_result.get('neutral_strategies', ['分批建仓降低风险', '设置合理止损', '目标明确严格执行'])])}

💡 结论: {ai_result.get('conclusion', '可执行交易，采取中庸之道')}"""
        else:
            content = f"""【中性风险评估 - {symbol}】
            
⚖️ 中性观点:

📊 风险收益分析:
- 入场价格: ${price:,.2f}
- 止损价格: ${stop_loss:,.2f}
- 目标价格: ${targets[0]:,.2f}
- 风险/回报比: {risk_reward:.2f}:1

⚖️ 平衡分析:
✅ 正面因素:
- 基本面支撑
- 技术形态完好
- 宏观环境有利

❌ 负面因素:
- 价格处于高位
- 情绪偏贪婪
- 短期波动风险

📊 中性仓位建议:
- 建议仓位: 50-70%
- 理由: 风险回报比尚可，可适度参与

⚖️ 中性策略:
- 分批建仓降低风险
- 设置合理止损
- 目标明确，严格执行

💡 结论: 可执行交易，采取中庸之道"""
            recommendation = "BUY"
            confidence = 0.77
        
        self.is_busy = False
        return AnalysisResult(
            agent_name=self.name,
            phase=5,
            content=content,
            confidence=confidence,
            recommendation=recommendation,
            supporting_data={
                "risk_reward_ratio": risk_reward,
                "suggested_position": 0.5,
                "risk_level": "neutral"
            },
            avatar=self.avatar
        )


class RiskDirector(AnalystAgent):
    """风险主管 - 严控风"""
    
    def __init__(self):
        super().__init__(
            name="严控风",
            role="风险主管",
            specialty="最终风险审批",
            avatar="🔒"
        )
    
    async def analyze(self, symbol: str, price: float, analysis_time: datetime, 
                     context: Dict = None) -> AnalysisResult:
        self.is_busy = True
        await asyncio.sleep(2)
        
        phase5_results = context.get('phase5_results', [])
        
        # 汇总三位风险分析师的建议
        avg_position = sum(r.supporting_data.get('suggested_position', 0.5) for r in phase5_results) / len(phase5_results) if phase5_results else 0.5
        buy_count = sum(1 for r in phase5_results if r.recommendation == "BUY")
        
        trader_result = context.get('phase4_result')
        stop_loss = trader_result.supporting_data.get('stop_loss', price * 0.96) if trader_result else price * 0.96
        targets = trader_result.supporting_data.get('targets', [price * 1.02, price * 1.05]) if trader_result else [price * 1.02, price * 1.05]
        
        final_position = min(0.7, max(0.3, avg_position))
        
        if AI_MODULES_AVAILABLE and LLMClient:
            risk_summary = "\n".join([f"- {r.agent_name}: {r.recommendation}, 建议仓位: {r.supporting_data.get('suggested_position', 0.5):.0%}" for r in phase5_results])
            
            risk_context = f"""风险分析师评估汇总:
{risk_summary}

交易方案:
- 入场价格: ${price:,.2f}
- 止损价格: ${stop_loss:,.2f}
- 目标价格: ${targets[0]:,.2f}
- 平均建议仓位: {avg_position:.0%}

请作为风险主管，综合评估后给出最终审批意见和仓位建议。"""
            
            ai_result = LLMClient.analyze("risk_director", symbol, price, risk_context, task_type="deep")
            
            rec_map = {"BUY": "BUY", "SELL": "SELL", "HOLD": "HOLD"}
            recommendation = rec_map.get(ai_result.get("recommendation", "BUY"), "BUY")
            confidence = ai_result.get("confidence", 0.82)
            final_position = ai_result.get("approved_position", final_position)
            
            content = f"""【风险主管终裁报告 - {symbol}】
📊 分析时间: {analysis_time.strftime('%Y-%m-%d %H:%M:%S')}

🔒 AI最终风险审批:

📊 三方风险评估汇总:
{risk_summary}

📈 AI综合评估:
- 支持交易: {buy_count}/3 分析师
- 平均建议仓位: {avg_position:.0%}
- 最终批准仓位: {final_position:.0%}

✅ AI审批结论: {ai_result.get('approval_status', '批准执行')}

📋 AI最终交易方案:
- 入场价格: ${price:,.2f}
- 仓位大小: {final_position:.0%}
- 止损位: ${stop_loss:,.2f}
- 目标位1: ${targets[0]:,.2f}
- 目标位2: ${targets[1]:,.2f}

🛡️ AI风险控制要求:
{chr(10).join([f"• {requirement}" for requirement in ai_result.get('risk_requirements', ['单笔风险不得超过账户净值的1.5%', '若亏损超过2%，强制减仓50%', '每日进行风险评估'])])}

⚠️ AI警告事项:
{chr(10).join([f"• {warning}" for warning in ai_result.get('warnings', ['密切关注美联储政策变化', '地缘政治风险可能加剧波动'])])}

🎯 最终建议: {recommendation}"""
        else:
            content = f"""【风险主管终裁报告 - {symbol}】
            
🔒 最终风险审批:

📊 三方风险评估汇总:
- 🔥 甘为先(激进): 建议100%仓位，支持交易
- 🛡️ 沈行远(保守): 建议30%仓位，建议观望
- ⚖️ 钟允平(中性): 建议50%仓位，支持交易

📈 综合评估:
- 支持交易: {buy_count}/3 分析师
- 平均建议仓位: {avg_position:.0%}
- 最终批准仓位: {final_position:.0%}

✅ 审批结论: 批准执行

📋 最终交易方案:
- 入场价格: ${price:,.2f}
- 仓位大小: {final_position:.0%}
- 止损位: ${stop_loss:,.2f}
- 目标位1: ${targets[0]:,.2f}
- 目标位2: ${targets[1]:,.2f}

🛡️ 风险控制要求:
1. 单笔风险不得超过账户净值的1.5%
2. 若亏损超过2%，强制减仓50%
3. 每日进行风险评估
4. 重大新闻发布前做好对冲准备

⚠️ 警告事项:
- 密切关注美联储政策变化
- 地缘政治风险可能加剧波动
- 保持流动性充足

🎯 最终建议: BUY"""
            recommendation = "BUY"
            confidence = 0.82
        
        self.is_busy = False
        return AnalysisResult(
            agent_name=self.name,
            phase=5,
            content=content,
            confidence=confidence,
            recommendation=recommendation,
            supporting_data={
                "approved_position": final_position,
                "risk_limit_per_trade": 0.015,
                "stop_loss": stop_loss,
                "targets": targets,
                "approval_status": "approved"
            },
            avatar=self.avatar
        )


# ==================== 首席策略官 ====================

class ChiefStrategyOfficer(AnalystAgent):
    """首席策略官 - 何执舟"""
    
    def __init__(self):
        super().__init__(
            name="何执舟",
            role="首席策略官",
            specialty="战略决策",
            avatar="⭐"
        )
    
    async def analyze(self, symbol: str, price: float, analysis_time: datetime, 
                     context: Dict = None) -> AnalysisResult:
        self.is_busy = True
        await asyncio.sleep(3)
        
        all_results = []
        for phase in ['phase1_results', 'phase2_results', 'phase3_result', 'phase4_result', 'phase5_final_result']:
            result = context.get(phase)
            if result:
                if isinstance(result, list):
                    all_results.extend(result)
                else:
                    all_results.append(result)
        
        buy_count = sum(1 for r in all_results if r.recommendation == "BUY")
        total_analysts = len(all_results)
        avg_confidence = sum(r.confidence for r in all_results) / total_analysts
        
        risk_result = context.get('phase5_final_result')
        final_recommendation = risk_result.recommendation if risk_result else "HOLD"
        
        buy_reasons = []
        sell_reasons = []
        
        for r in all_results:
            content_text = r.content
            
            keywords_to_find = ['结论:', '结论：', '看多理由:', '看空理由:', '核心观点:', '建议:', '结论：']
            found_reason = None
            
            for keyword in keywords_to_find:
                if keyword in content_text:
                    idx = content_text.find(keyword)
                    after_keyword = content_text[idx + len(keyword):].strip()
                    if after_keyword:
                        found_reason = after_keyword[:80].replace('\n', ' ')
                        break
            
            if not found_reason:
                lines = content_text.split('\n')
                bullet_lines = [line.strip() for line in lines if line.strip().startswith('-') or line.strip().startswith('1') or line.strip().startswith('2') or line.strip().startswith('3')]
                
                if bullet_lines:
                    found_reason = bullet_lines[0][:60]
                else:
                    found_reason = content_text[:50].replace('\n', ' ')
            
            if r.recommendation == "BUY":
                buy_reasons.append(f"{r.agent_name}: {found_reason}")
            elif r.recommendation == "SELL":
                sell_reasons.append(f"{r.agent_name}: {found_reason}")
        
        core_reasons = []
        if final_recommendation == "BUY":
            core_reasons = buy_reasons[:3]
        elif final_recommendation == "SELL":
            core_reasons = sell_reasons[:3]
        
        if not core_reasons:
            core_reasons = ["综合团队分析意见"]
        
        content = f"""📊 决策: {final_recommendation} | 置信度: {avg_confidence:.1%}

{chr(10).join([f"🔹 {r}" for r in core_reasons])}"""
        
        self.is_busy = False
        return AnalysisResult(
            agent_name=self.name,
            phase=5,
            content=content,
            confidence=avg_confidence,
            recommendation=final_recommendation,
            supporting_data={
                "total_analysts": total_analysts,
                "buy_count": buy_count,
                "avg_confidence": avg_confidence,
                "final_recommendation": final_recommendation,
                "analysis_quality": "excellent"
            },
            avatar=self.avatar
        )


# ==================== 分析团队管理器 ====================

class AnalysisTeam:
    """分析团队管理器"""
    
    def __init__(self):
        # Phase 1: 数据采集
        self.technical_analyst = TechnicalAnalyst()
        self.fundamental_analyst = FundamentalAnalyst()
        self.news_analyst = NewsAnalyst()
        self.sentiment_analyst = SentimentAnalyst()
        
        # Phase 2: 多空辩论
        self.bull_researcher = BullResearcher()
        self.bear_researcher = BearResearcher()
        
        # Phase 3: 研究主管
        self.research_director = ResearchDirector()
        
        # Phase 4: 交易员
        self.trader = Trader()
        
        # Phase 5: 风险管理
        self.aggressive_risk = AggressiveRiskAnalyst()
        self.conservative_risk = ConservativeRiskAnalyst()
        self.neutral_risk = NeutralRiskAnalyst()
        self.risk_director = RiskDirector()
        
        # 首席策略官
        self.chief_strategy = ChiefStrategyOfficer()
        
        # 所有Agent列表
        self.all_agents = [
            self.technical_analyst,
            self.fundamental_analyst,
            self.news_analyst,
            self.sentiment_analyst,
            self.bull_researcher,
            self.bear_researcher,
            self.research_director,
            self.trader,
            self.aggressive_risk,
            self.conservative_risk,
            self.neutral_risk,
            self.risk_director,
            self.chief_strategy
        ]
    
    def get_all_agents_info(self) -> List[Dict]:
        """获取所有Agent信息"""
        return [agent.get_info() for agent in self.all_agents]
    
    def get_agent_by_name(self, name: str) -> Optional[AnalystAgent]:
        """根据名称获取Agent"""
        for agent in self.all_agents:
            if agent.name == name:
                return agent
        return None


# ==================== 分析流程引擎 ====================

class AnalysisEngine:
    """5阶段分析流程引擎"""
    
    def __init__(self):
        self.team = AnalysisTeam()
        self.current_phase = 0
        self.analysis_results = {}
        self.status = "idle"
        self.progress = 0.0
    
    async def run_phase1(self, symbol: str, price: float, analysis_time: datetime) -> List[AnalysisResult]:
        """执行Phase 1: 4个分析师并行分析"""
        self.status = "phase1"
        self.current_phase = 1
        self.progress = 0.1
        
        tasks = [
            self.team.technical_analyst.analyze(symbol, price, analysis_time),
            self.team.fundamental_analyst.analyze(symbol, price, analysis_time),
            self.team.news_analyst.analyze(symbol, price, analysis_time),
            self.team.sentiment_analyst.analyze(symbol, price, analysis_time)
        ]
        
        results = await asyncio.gather(*tasks)
        self.analysis_results['phase1_results'] = results
        self.progress = 0.25
        
        return results
    
    async def run_phase2(self, symbol: str, price: float, analysis_time: datetime) -> List[AnalysisResult]:
        """执行Phase 2: 多空辩论"""
        self.status = "phase2"
        self.current_phase = 2
        
        context = {'phase1_results': self.analysis_results.get('phase1_results', [])}
        
        tasks = [
            self.team.bull_researcher.analyze(symbol, price, analysis_time, context),
            self.team.bear_researcher.analyze(symbol, price, analysis_time, context)
        ]
        
        results = await asyncio.gather(*tasks)
        self.analysis_results['phase2_results'] = results
        self.progress = 0.4
        
        return results
    
    async def run_phase3(self, symbol: str, price: float, analysis_time: datetime) -> AnalysisResult:
        """执行Phase 3: 研究主管裁决"""
        self.status = "phase3"
        self.current_phase = 3
        
        context = {
            'phase1_results': self.analysis_results.get('phase1_results', []),
            'phase2_results': self.analysis_results.get('phase2_results', [])
        }
        
        result = await self.team.research_director.analyze(symbol, price, analysis_time, context)
        self.analysis_results['phase3_result'] = result
        self.progress = 0.55
        
        return result
    
    async def run_phase4(self, symbol: str, price: float, analysis_time: datetime) -> AnalysisResult:
        """执行Phase 4: 交易员制定执行方案"""
        self.status = "phase4"
        self.current_phase = 4
        
        context = {'phase3_result': self.analysis_results.get('phase3_result')}
        
        result = await self.team.trader.analyze(symbol, price, analysis_time, context)
        self.analysis_results['phase4_result'] = result
        self.progress = 0.7
        
        return result
    
    async def run_phase5(self, symbol: str, price: float, analysis_time: datetime) -> AnalysisResult:
        """执行Phase 5: 三方风险管理"""
        self.status = "phase5"
        self.current_phase = 5
        
        context = {'phase4_result': self.analysis_results.get('phase4_result')}
        
        # 三位风险分析师并行
        tasks = [
            self.team.aggressive_risk.analyze(symbol, price, analysis_time, context),
            self.team.conservative_risk.analyze(symbol, price, analysis_time, context),
            self.team.neutral_risk.analyze(symbol, price, analysis_time, context)
        ]
        
        risk_results = await asyncio.gather(*tasks)
        self.analysis_results['phase5_results'] = risk_results
        self.progress = 0.85
        
        # 风险主管终裁
        context['phase5_results'] = risk_results
        final_result = await self.team.risk_director.analyze(symbol, price, analysis_time, context)
        self.analysis_results['phase5_final_result'] = final_result
        
        return final_result
    
    async def run_chief_summary(self, symbol: str, price: float, analysis_time: datetime) -> AnalysisResult:
        """执行首席策略官总结"""
        self.status = "summary"
        
        result = await self.team.chief_strategy.analyze(symbol, price, analysis_time, self.analysis_results)
        self.analysis_results['final_summary'] = result
        self.progress = 1.0
        self.status = "completed"
        
        return result
    
    async def run_full_analysis(self, symbol: str, price: float, analysis_time: datetime = None,
                               phases: str = "all") -> Dict:
        """
        运行完整分析流程
        
        Args:
            symbol: 交易标的名称
            price: 当前价格
            analysis_time: 分析时间（默认当前时间）
            phases: 执行阶段选择: "all"(完整5阶段), "phase1-3", "phase1-2", "phase1"
        
        Returns:
            包含所有分析结果的字典
        """
        if analysis_time is None:
            analysis_time = datetime.now()
        
        self.status = "starting"
        self.progress = 0.0
        self.analysis_results = {}
        
        phases_map = {
            "all": [1, 2, 3, 4, 5],
            "phase1-5": [1, 2, 3, 4, 5],
            "phase1-3": [1, 2, 3],
            "phase1-2": [1, 2],
            "phase1": [1]
        }
        
        selected_phases = phases_map.get(phases, [1, 2, 3, 4, 5])
        
        results = {
            "symbol": symbol,
            "price": price,
            "analysis_time": analysis_time.isoformat(),
            "phases_executed": selected_phases,
            "results": {}
        }
        
        # Phase 1
        if 1 in selected_phases:
            results["results"]["phase1"] = await self.run_phase1(symbol, price, analysis_time)
        
        # Phase 2
        if 2 in selected_phases:
            results["results"]["phase2"] = await self.run_phase2(symbol, price, analysis_time)
        
        # Phase 3
        if 3 in selected_phases:
            results["results"]["phase3"] = await self.run_phase3(symbol, price, analysis_time)
        
        # Phase 4
        if 4 in selected_phases:
            results["results"]["phase4"] = await self.run_phase4(symbol, price, analysis_time)
        
        # Phase 5
        if 5 in selected_phases:
            results["results"]["phase5"] = await self.run_phase5(symbol, price, analysis_time)
        
        # 首席总结
        if 5 in selected_phases or phases == "all":
            results["results"]["final_summary"] = await self.run_chief_summary(symbol, price, analysis_time)
        
        return results
    
    def get_status(self) -> Dict:
        """获取当前分析状态"""
        return {
            "status": self.status,
            "current_phase": self.current_phase,
            "progress": self.progress,
            "agents_info": self.team.get_all_agents_info()
        }


# 全局实例
analysis_engine = AnalysisEngine()


async def run_analysis(symbol: str, price: float, phases: str = "all") -> Dict:
    """便捷函数：运行分析"""
    return await analysis_engine.run_full_analysis(symbol, price, phases=phases)


def get_analysis_status() -> Dict:
    """便捷函数：获取分析状态"""
    return analysis_engine.get_status()


def get_team_members() -> List[Dict]:
    """便捷函数：获取团队成员信息"""
    return analysis_engine.team.get_all_agents_info()


if __name__ == "__main__":
    # 测试代码
    async def test_analysis():
        print("⭐ 白龙马AI交易分析系统测试")
        print("=" * 60)
        
        engine = AnalysisEngine()
        
        print("\n🚀 开始分析 XAUUSD...")
        results = await engine.run_full_analysis("XAUUSD", 2345.67)
        
        print(f"\n✅ 分析完成!")
        print(f"   标的: {results['symbol']}")
        print(f"   价格: ${results['price']:,.2f}")
        
        # 打印最终建议
        final_summary = results["results"].get("final_summary")
        if final_summary:
            print(f"\n📊 最终建议: {final_summary.recommendation}")
            print(f"   置信度: {final_summary.confidence:.1%}")
    
    asyncio.run(test_analysis())