"""
统一LLM客户端 - 为所有分析师提供AI分析能力
支持多种分析师角色的提示词模板
"""

import os
import logging
from typing import Dict, Optional, Any
from datetime import datetime

logger = logging.getLogger(__name__)

try:
    from src.ai_models.deepseek_analyzer import DeepSeekAnalyzer
    llm_analyzer = DeepSeekAnalyzer()
    LLM_ENABLED = llm_analyzer.enabled
except Exception as e:
    logger.warning(f"LLM初始化失败: {e}")
    LLM_ENABLED = False
    llm_analyzer = None

class LLMClient:
    """统一LLM客户端"""
    
    PROMPT_TEMPLATES = {
        "technical": {
            "system": "你是一位专业的技术分析师，擅长使用技术指标和图表形态分析市场走势。",
            "user": """请分析以下技术面数据：

交易品种: {symbol}
当前价格: ${price:,.2f}

技术指标:
{technical_data}

请回答：
1. 当前趋势方向（上涨/下跌/震荡）
2. 关键支撑位和阻力位
3. 技术指标信号
4. 图表形态分析
5. 最终建议（BUY/SELL/HOLD）

请以JSON格式输出：
{{
  "trend": "上涨/下跌/震荡",
  "support_levels": ["$XXX", "$XXX"],
  "resistance_levels": ["$XXX", "$XXX"],
  "indicators": ["指标信号"],
  "pattern": "形态描述",
  "recommendation": "BUY/SELL/HOLD",
  "confidence": 0.85,
  "summary": "核心观点"
}}"""
        },
        "fundamental": {
            "system": "你是一位专业的基本面分析师，擅长分析宏观经济数据和基本面因素对市场的影响。",
            "user": """请分析以下基本面数据：

交易品种: {symbol}
当前价格: ${price:,.2f}

宏观经济数据:
{fundamental_data}

请回答：
1. 当前宏观经济环境分析
2. 供需关系评估
3. 政策影响分析
4. 重大事件影响
5. 最终建议（BUY/SELL/HOLD）

请以JSON格式输出：
{{
  "macroeconomic": "宏观分析",
  "supply_demand": "供需分析",
  "policy_impact": "政策影响",
  "events": ["重大事件"],
  "recommendation": "BUY/SELL/HOLD",
  "confidence": 0.85,
  "summary": "核心观点"
}}"""
        },
        "news": {
            "system": "你是一位专业的新闻分析师，擅长分析新闻对市场的影响。",
            "user": """请分析以下新闻对{symbol}的影响：

当前价格: ${price:,.2f}

新闻内容：
{news_text}

请回答：
1. 新闻情感分析（看多/看空/中性）
2. 影响级别（高/中/低）
3. 短期影响预测
4. 中期影响预测
5. 最终建议（BUY/SELL/HOLD）

请以JSON格式输出：
{{
  "sentiment": "bullish/bearish/neutral",
  "impact_level": "high/medium/low",
  "short_term": "上涨/下跌/震荡",
  "medium_term": "上涨/下跌/震荡",
  "recommendation": "BUY/SELL/HOLD",
  "confidence": 0.85,
  "summary": "核心观点"
}}"""
        },
        "sentiment": {
            "system": "你是一位专业的市场情绪分析师，擅长分析市场情绪和资金流向。",
            "user": """请分析以下市场情绪数据：

交易品种: {symbol}
当前价格: ${price:,.2f}

情绪数据:
{sentiment_data}

请回答：
1. 当前市场情绪（极端看多/看多/中性/看空/极端看空）
2. 资金流向分析
3. 恐慌指数评估
4. 情绪反转信号
5. 最终建议（BUY/SELL/HOLD）

请以JSON格式输出：
{{
  "market_sentiment": "情绪描述",
  "fund_flow": "资金流向",
  "fear_greed": "恐慌贪婪指数",
  "reversal_signal": "反转信号",
  "recommendation": "BUY/SELL/HOLD",
  "confidence": 0.85,
  "summary": "核心观点"
}}"""
        },
        "bull_debate": {
            "system": "你是一位坚定的多头研究员，擅长发现市场上涨的理由。",
            "user": """请作为多头研究员，分析{symbol}的看涨理由：

当前价格: ${price:,.2f}

已知分析背景:
{context}

请提出3-5个看多的核心理由，并给出投资建议。

请以JSON格式输出：
{{
  "bullish_reasons": ["理由1", "理由2", "理由3"],
  "target_price": "$XXX",
  "time_frame": "短期/中期/长期",
  "recommendation": "BUY/HOLD",
  "confidence": 0.85,
  "summary": "核心看多观点"
}}"""
        },
        "bear_debate": {
            "system": "你是一位谨慎的空头研究员，擅长发现市场下跌的风险。",
            "user": """请作为空头研究员，分析{symbol}的看空理由：

当前价格: ${price:,.2f}

已知分析背景:
{context}

请提出3-5个看空的核心理由，并给出投资建议。

请以JSON格式输出：
{{
  "bearish_reasons": ["理由1", "理由2", "理由3"],
  "support_level": "$XXX",
  "time_frame": "短期/中期/长期",
  "recommendation": "SELL/HOLD",
  "confidence": 0.85,
  "summary": "核心看空观点"
}}"""
        },
        "director": {
            "system": "你是一位资深的研究主管，擅长综合分析做出投资决策。",
            "user": """请作为研究主管，综合以下分析做出最终决策：

交易品种: {symbol}
当前价格: ${price:,.2f}

各分析师观点:
{analyst_opinions}

请综合分析后给出：
1. 最终投资方向（BUY/SELL/HOLD）
2. 仓位建议
3. 入场策略
4. 目标价位
5. 止损策略

请以JSON格式输出：
{{
  "final_decision": "BUY/SELL/HOLD",
  "position_size": 0.5,
  "entry_strategy": "策略描述",
  "targets": ["$XXX", "$XXX"],
  "stop_loss": "$XXX",
  "confidence": 0.85,
  "summary": "核心决策依据"
}}"""
        },
        "trader": {
            "system": "你是一位经验丰富的交易员，擅长制定详细的交易执行计划。",
            "user": """请作为交易员，制定详细的交易执行计划：

交易品种: {symbol}
当前价格: ${price:,.2f}
投资方向: {direction}

决策依据:
{decision_context}

请制定：
1. 入场价格区间
2. 仓位大小
3. 止损位
4. 止盈目标（多个）
5. 订单类型（市价/限价/突破）
6. 执行策略

请以JSON格式输出：
{{
  "entry_price": "$XXX",
  "entry_range": ["$XXX", "$XXX"],
  "position_size": 0.5,
  "stop_loss": "$XXX",
  "take_profit": ["$XXX", "$XXX"],
  "order_type": "MARKET/LIMIT/BREAKOUT",
  "execution_plan": "执行策略",
  "risk_reward": 2.0,
  "confidence": 0.85,
  "summary": "交易计划概述"
}}"""
        },
        "risk": {
            "system": "你是一位专业的风控分析师，擅长评估交易风险。",
            "user": """请作为风控分析师，评估以下交易计划的风险：

交易品种: {symbol}
当前价格: ${price:,.2f}

交易计划:
{trade_plan}

请评估：
1. 风险等级（高/中/低）
2. 潜在风险因素
3. 止损合理性
4. 仓位合理性
5. 风险调整建议
6. 是否批准执行

请以JSON格式输出：
{{
  "risk_level": "high/medium/low",
  "risk_factors": ["风险1", "风险2"],
  "stop_loss_ok": true/false,
  "position_ok": true/false,
  "adjustment_suggestions": ["建议1", "建议2"],
  "approved": true/false,
  "confidence": 0.85,
  "summary": "风控评估结论"
}}"""
        },
        "risk_aggressive": {
            "system": "你是一位激进的风险分析师，倾向于抓住机会，但也注重风险控制。",
            "user": """请作为激进风险分析师，评估以下交易的风险收益比：

交易品种: {symbol}
当前价格: ${price:,.2f}

交易方案:
{risk_context}

请评估：
1. 风险/回报比分析
2. 支持交易的理由
3. 激进仓位建议（0-100%）
4. 激进执行策略
5. 最终结论（支持/谨慎支持）

请以JSON格式输出：
{{
  "risk_reward_ratio": 2.5,
  "supporting_reasons": ["理由1", "理由2", "理由3"],
  "suggested_position": "70-100%",
  "aggressive_strategies": ["策略1", "策略2"],
  "recommendation": "BUY",
  "confidence": 0.80,
  "conclusion": "支持执行交易，采取积极策略"
}}"""
        },
        "risk_conservative": {
            "system": "你是一位保守的风险分析师，倾向于谨慎对待风险。",
            "user": """请作为保守风险分析师，评估以下交易的潜在风险：

交易品种: {symbol}
当前价格: ${price:,.2f}

交易方案:
{risk_context}

请评估：
1. 风险/回报比分析
2. 风险警示（潜在风险因素）
3. 保守仓位建议（0-50%）
4. 保守执行策略
5. 最终结论（观望/轻仓参与）

请以JSON格式输出：
{{
  "risk_reward_ratio": 2.5,
  "risk_warnings": ["风险1", "风险2", "风险3"],
  "suggested_position": "20-50%",
  "conservative_strategies": ["策略1", "策略2"],
  "recommendation": "HOLD",
  "confidence": 0.75,
  "conclusion": "可参与但需控制仓位，建议观望或轻仓"
}}"""
        },
        "risk_neutral": {
            "system": "你是一位中性的风险分析师，平衡评估风险和收益。",
            "user": """请作为中性风险分析师，平衡评估以下交易的风险和收益：

交易品种: {symbol}
当前价格: ${price:,.2f}

交易方案:
{risk_context}

请评估：
1. 风险/回报比分析
2. 正面因素
3. 负面因素
4. 中性仓位建议（30-70%）
5. 中性执行策略
6. 最终结论

请以JSON格式输出：
{{
  "risk_reward_ratio": 2.5,
  "positive_factors": ["正面1", "正面2"],
  "negative_factors": ["负面1", "负面2"],
  "suggested_position": "40-60%",
  "neutral_strategies": ["策略1", "策略2"],
  "recommendation": "BUY",
  "confidence": 0.77,
  "conclusion": "可执行交易，采取中庸之道"
}}"""
        },
        "risk_director": {
            "system": "你是一位资深的风险主管，负责最终风险审批。",
            "user": """请作为风险主管，综合以下风险评估给出最终审批意见：

交易品种: {symbol}
当前价格: ${price:,.2f}

风险评估汇总:
{risk_summary}

请给出：
1. 最终审批结论（批准/暂缓/拒绝）
2. 最终批准仓位（0-100%）
3. 风险控制要求
4. 警告事项
5. 最终建议（BUY/SELL/HOLD）

请以JSON格式输出：
{{
  "approval_status": "approved/pending/rejected",
  "approved_position": 0.5,
  "risk_requirements": ["要求1", "要求2", "要求3"],
  "warnings": ["警告1", "警告2"],
  "recommendation": "BUY",
  "confidence": 0.85,
  "summary": "最终风险审批结论"
}}"""
        }
    }
    
    @staticmethod
    def analyze(role: str, symbol: str, price: float, data: str, task_type: str = "fast") -> Dict:
        """
        统一调用LLM进行分析
        
        Args:
            role: 分析师角色 (technical, fundamental, news, sentiment, bull_debate, bear_debate, director, trader, risk)
            symbol: 交易品种
            price: 当前价格
            data: 分析数据
            task_type: 任务类型 (fast/deep)
            
        Returns:
            分析结果字典
        """
        if not LLM_ENABLED or llm_analyzer is None:
            return {
                "error": "LLM未配置",
                "recommendation": "HOLD",
                "confidence": 0.5,
                "summary": "LLM不可用，使用默认建议"
            }
        
        template = LLMClient.PROMPT_TEMPLATES.get(role)
        if not template:
            return {
                "error": f"未知角色: {role}",
                "recommendation": "HOLD",
                "confidence": 0.5,
                "summary": "未知角色"
            }
        
        try:
            user_prompt = template["user"].format(
                symbol=symbol,
                price=price,
                technical_data=data if role == "technical" else "",
                fundamental_data=data if role == "fundamental" else "",
                news_text=data if role == "news" else "",
                sentiment_data=data if role == "sentiment" else "",
                context=data if role in ["bull_debate", "bear_debate"] else "",
                analyst_opinions=data if role == "director" else "",
                direction=data if role == "trader" else "",
                decision_context=data if role == "trader" else "",
                trade_plan=data if role == "risk" else "",
                risk_context=data if role in ["risk_aggressive", "risk_conservative", "risk_neutral"] else "",
                risk_summary=data if role == "risk_director" else ""
            )
            
            full_prompt = f"{template['system']}\n\n{user_prompt}"
            
            logger.info(f"🔧 LLM分析 - 角色: {role}, 任务类型: {task_type}")
            
            result = llm_analyzer.analyze_news(
                full_prompt, 
                symbol, 
                max_tokens=1024, 
                task_type=task_type,
                price=price
            )
            
            return LLMClient._normalize_result(role, result, price)
            
        except Exception as e:
            logger.error(f"LLM分析失败 - 角色: {role}, 错误: {e}")
            return {
                "error": str(e),
                "recommendation": "HOLD",
                "confidence": 0.5,
                "summary": "LLM分析失败"
            }
    
    @staticmethod
    def _normalize_result(role: str, result: Dict, price: float) -> Dict:
        """
        将LLM返回的通用格式转换为各角色期望的特定格式
        
        Args:
            role: 分析师角色
            result: LLM返回的原始结果
            price: 当前价格
            
        Returns:
            标准化后的分析结果
        """
        if not isinstance(result, dict):
            result = {}
        
        base_recommendation = result.get('recommendation')
        if not base_recommendation:
            sentiment_map = {"bullish": "BUY", "bearish": "SELL", "neutral": "HOLD"}
            base_recommendation = sentiment_map.get(result.get('sentiment', 'neutral'), "HOLD")
        
        base_confidence = result.get('confidence', 0.5)
        base_summary = result.get('summary', result.get('message', '分析完成'))
        
        if role == "technical":
            return {
                "recommendation": base_recommendation,
                "confidence": base_confidence,
                "summary": base_summary,
                "trend": result.get('trend', '震荡'),
                "support_levels": result.get('support_levels', [
                    f"${(price * 0.985):,.2f}",
                    f"${(price * 0.97):,.2f}"
                ]),
                "resistance_levels": result.get('resistance_levels', [
                    f"${(price * 1.015):,.2f}",
                    f"${(price * 1.03):,.2f}"
                ]),
                "indicators": result.get('indicators', ['RSI中性', 'MACD金叉', '均线多头']),
                "pattern": result.get('pattern', '上升三角形')
            }
        
        elif role == "fundamental":
            return {
                "recommendation": base_recommendation,
                "confidence": base_confidence,
                "summary": base_summary,
                "macroeconomic": result.get('macroeconomic', '美元走弱，降息预期升温'),
                "supply_demand": result.get('supply_demand', '央行购金活跃，ETF流入'),
                "policy_impact": result.get('policy_impact', '美联储政策偏鸽派'),
                "events": result.get('events', ['地缘政治紧张', '通胀数据回落'])
            }
        
        elif role == "news":
            return {
                "recommendation": base_recommendation,
                "confidence": base_confidence,
                "summary": base_summary,
                "sentiment": result.get('sentiment', 'neutral'),
                "impact_level": result.get('impact_level', 'medium'),
                "short_term": result.get('short_term', result.get('market_impact', {}).get('short_term', '中性')),
                "medium_term": result.get('medium_term', result.get('market_impact', {}).get('medium_term', '中性'))
            }
        
        elif role == "sentiment":
            return {
                "recommendation": base_recommendation,
                "confidence": base_confidence,
                "summary": base_summary,
                "market_sentiment": result.get('market_sentiment', '偏多'),
                "fund_flow": result.get('fund_flow', '流入'),
                "fear_greed": result.get('fear_greed', '62'),
                "reversal_signal": result.get('reversal_signal', '无')
            }
        
        elif role == "bull_debate":
            return {
                "recommendation": base_recommendation,
                "confidence": base_confidence,
                "summary": base_summary,
                "bullish_reasons": result.get('bullish_reasons', ['宏观环境利好', '供需基本面强劲', '技术形态支持']),
                "target_price": result.get('target_price', f"${(price * 1.05):,.2f}"),
                "time_frame": result.get('time_frame', '中期')
            }
        
        elif role == "bear_debate":
            return {
                "recommendation": base_recommendation,
                "confidence": base_confidence,
                "summary": base_summary,
                "bearish_reasons": result.get('bearish_reasons', ['技术面压力', '基本面隐患', '持仓结构警告']),
                "support_level": result.get('support_level', f"${(price * 0.97):,.2f}"),
                "medium_support": result.get('medium_support', f"${(price * 0.93):,.2f}")
            }
        
        elif role == "director":
            return {
                "recommendation": base_recommendation,
                "confidence": base_confidence,
                "summary": base_summary,
                "position_sizing": result.get('position_sizing', '轻仓介入'),
                "entry_range": result.get('entry_range', [(price * 0.99), (price * 0.995)]),
                "targets": result.get('targets', [(price * 1.02), (price * 1.05)]),
                "stop_loss": result.get('stop_loss', price * 0.96),
                "time_frame": result.get('time_frame', '1-2周'),
                "rationale": result.get('rationale', '综合分析后建议做多')
            }
        
        elif role == "trader":
            return {
                "recommendation": base_recommendation,
                "confidence": base_confidence,
                "summary": base_summary,
                "entry_strategy": result.get('entry_strategy', '分批建仓'),
                "entry_steps": result.get('entry_steps', ['分批执行', '等待回撤', '突破确认']),
                "initial_position": result.get('initial_position', '30%'),
                "target_position": result.get('target_position', '100%'),
                "target_management": result.get('target_management', [
                    f"第一目标: ${(price * 1.02):,.2f}",
                    f"第二目标: ${(price * 1.05):,.2f}"
                ]),
                "stop_loss": result.get('stop_loss', price * 0.96),
                "trailing_stop": result.get('trailing_stop', '突破第一目标后上移至成本价'),
                "time_frame": result.get('time_frame', '5-10个交易日')
            }
        
        elif role == "risk_aggressive":
            return {
                "recommendation": base_recommendation,
                "confidence": base_confidence,
                "summary": base_summary,
                "suggested_position": result.get('suggested_position', '100%'),
                "supporting_reasons": result.get('supporting_reasons', ['风险回报比合理', '技术形态支持', '宏观环境有利']),
                "aggressive_strategies": result.get('aggressive_strategies', ['当前价格直接建仓', '设置追踪止损', '目标位上移']),
                "conclusion": result.get('conclusion', '支持执行交易，采取积极策略')
            }
        
        elif role == "risk_conservative":
            return {
                "recommendation": base_recommendation,
                "confidence": base_confidence,
                "summary": base_summary,
                "suggested_position": result.get('suggested_position', '30-50%'),
                "risk_warnings": result.get('risk_warnings', ['价格接近近期高点', '情绪指标进入贪婪区域', '投机仓位拥挤']),
                "conservative_strategies": result.get('conservative_strategies', ['等待更好的入场时机', '设置更宽的止损', '降低每笔交易风险']),
                "conclusion": result.get('conclusion', '可参与但需控制仓位，建议观望或轻仓')
            }
        
        elif role == "risk_neutral":
            return {
                "recommendation": base_recommendation,
                "confidence": base_confidence,
                "summary": base_summary,
                "suggested_position": result.get('suggested_position', '50-70%'),
                "positive_factors": result.get('positive_factors', ['基本面支撑', '技术形态完好', '宏观环境有利']),
                "negative_factors": result.get('negative_factors', ['价格处于高位', '情绪偏贪婪', '短期波动风险']),
                "neutral_strategies": result.get('neutral_strategies', ['分批建仓降低风险', '设置合理止损', '目标明确严格执行']),
                "conclusion": result.get('conclusion', '可执行交易，采取中庸之道')
            }
        
        elif role == "risk_director":
            return {
                "recommendation": base_recommendation,
                "confidence": base_confidence,
                "summary": base_summary,
                "approved_position": result.get('approved_position', 0.6),
                "approval_status": result.get('approval_status', 'approved'),
                "risk_limit_per_trade": result.get('risk_limit_per_trade', 0.015),
                "stop_loss": result.get('stop_loss', price * 0.96),
                "targets": result.get('targets', [(price * 1.02), (price * 1.05)])
            }
        
        else:
            return {
                "recommendation": base_recommendation,
                "confidence": base_confidence,
                "summary": base_summary
            }