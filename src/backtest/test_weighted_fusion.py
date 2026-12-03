"""
加权融合引擎回测脚本 - 验证日内交易优化效果

测试内容：
1. WeightedFusionEngine信号生成频率
2. 动态阈值适应性
3. 与旧DS融合引擎对比
4. 每日信号数量统计
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from loguru import logger

from agents.weighted_fusion_engine import WeightedFusionEngine
from agents.decision_fusion import DecisionFusionEngine
from agents.signal_types import SignalType, create_signal


def generate_test_signals(scenario: str) -> dict:
    """
    生成测试场景的Agent信号
    
    Args:
        scenario: 测试场景名称
    
    Returns:
        Dict[str, TradingSignal]
    """
    scenarios = {
        # 场景1: 强趋势BUY（所有Agent一致）
        'strong_buy': {
            'TechnicalAgent': create_signal(
                agent_name='TechnicalAgent',
                signal='buy',
                confidence=0.75,
                reasoning='M5/H1/H4三周期共振看涨'
            ),
            'FundamentalAgent': create_signal(
                agent_name='FundamentalAgent',
                signal='buy',
                confidence=0.80,
                reasoning='降息预期+通胀降温'
            ),
            'SentimentAgent': create_signal(
                agent_name='SentimentAgent',
                signal='buy',
                confidence=0.65,
                reasoning='市场情绪乐观'
            ),
            'BreakoutPullbackAgent': create_signal(
                agent_name='BreakoutPullbackAgent',
                signal='buy',
                confidence=0.60,
                reasoning='突破回调确认'
            ),
            'RiskAgent': create_signal(
                agent_name='RiskAgent',
                signal='hold',
                confidence=0.50,
                reasoning='风险检查通过',
                metadata={'veto': False}
            )
        },
        
        # 场景2: 中等强度SELL
        'moderate_sell': {
            'TechnicalAgent': create_signal(
                agent_name='TechnicalAgent',
                signal='sell',
                confidence=0.65,
                reasoning='RSI超买+阻力位'
            ),
            'FundamentalAgent': create_signal(
                agent_name='FundamentalAgent',
                signal='sell',
                confidence=0.70,
                reasoning='加息预期'
            ),
            'SentimentAgent': create_signal(
                agent_name='SentimentAgent',
                signal='hold',
                confidence=0.80,
                reasoning='情绪中性'
            ),
            'BreakoutPullbackAgent': create_signal(
                agent_name='BreakoutPullbackAgent',
                signal='hold',
                confidence=0.50,
                reasoning='无明确形态'
            ),
            'RiskAgent': create_signal(
                agent_name='RiskAgent',
                signal='hold',
                confidence=0.50,
                reasoning='风险检查通过',
                metadata={'veto': False}
            )
        },
        
        # 场景3: 震荡市分歧
        'choppy_market': {
            'TechnicalAgent': create_signal(
                agent_name='TechnicalAgent',
                signal='buy',
                confidence=0.45,
                reasoning='短期支撑反弹'
            ),
            'FundamentalAgent': create_signal(
                agent_name='FundamentalAgent',
                signal='sell',
                confidence=0.50,
                reasoning='宏观数据利空'
            ),
            'SentimentAgent': create_signal(
                agent_name='SentimentAgent',
                signal='hold',
                confidence=0.90,
                reasoning='情绪极度中性'
            ),
            'BreakoutPullbackAgent': create_signal(
                agent_name='BreakoutPullbackAgent',
                signal='hold',
                confidence=0.50,
                reasoning='震荡整理'
            ),
            'RiskAgent': create_signal(
                agent_name='RiskAgent',
                signal='hold',
                confidence=0.50,
                reasoning='风险检查通过',
                metadata={'veto': False}
            )
        },
        
        # 场景4: 弱信号（接近阈值）
        'weak_signal': {
            'TechnicalAgent': create_signal(
                agent_name='TechnicalAgent',
                signal='buy',
                confidence=0.50,
                reasoning='轻微看涨'
            ),
            'FundamentalAgent': create_signal(
                agent_name='FundamentalAgent',
                signal='hold',
                confidence=0.60,
                reasoning='无明显倾向'
            ),
            'SentimentAgent': create_signal(
                agent_name='SentimentAgent',
                signal='hold',
                confidence=0.70,
                reasoning='情绪观望'
            ),
            'BreakoutPullbackAgent': create_signal(
                agent_name='BreakoutPullbackAgent',
                signal='hold',
                confidence=0.50,
                reasoning='无形态'
            ),
            'RiskAgent': create_signal(
                agent_name='RiskAgent',
                signal='hold',
                confidence=0.50,
                reasoning='风险检查通过',
                metadata={'veto': False}
            )
        },
        
        # 场景5: 风控否决
        'risk_veto': {
            'TechnicalAgent': create_signal(
                agent_name='TechnicalAgent',
                signal='buy',
                confidence=0.80,
                reasoning='强烈看涨'
            ),
            'FundamentalAgent': create_signal(
                agent_name='FundamentalAgent',
                signal='buy',
                confidence=0.75,
                reasoning='基本面支持'
            ),
            'SentimentAgent': create_signal(
                agent_name='SentimentAgent',
                signal='buy',
                confidence=0.70,
                reasoning='情绪乐观'
            ),
            'BreakoutPullbackAgent': create_signal(
                agent_name='BreakoutPullbackAgent',
                signal='buy',
                confidence=0.65,
                reasoning='突破确认'
            ),
            'RiskAgent': create_signal(
                agent_name='RiskAgent',
                signal='hold',
                confidence=0.50,
                reasoning='波动率过高，建议观望',
                metadata={'veto': True}  # ⚠️ 一票否决
            )
        }
    }
    
    return scenarios.get(scenario, scenarios['strong_buy'])


def test_weighted_fusion():
    """测试加权融合引擎"""
    
    logger.info("="*80)
    logger.info("🧪 加权融合引擎回测")
    logger.info("="*80)
    
    # 创建新引擎
    weighted_engine = WeightedFusionEngine(config={
        'base_threshold': 0.30,
        'min_threshold': 0.25,
        'max_threshold': 0.40
    })
    
    # 创建旧引擎（对比）
    old_engine = DecisionFusionEngine()
    
    # 测试场景
    test_scenarios = [
        ('强趋势BUY', 'strong_buy', {'trend_strength': 0.85, 'volatility_ratio': 1.0}),
        ('中等SELL', 'moderate_sell', {'trend_strength': 0.60, 'volatility_ratio': 1.2}),
        ('震荡分歧', 'choppy_market', {'trend_strength': 0.20, 'volatility_ratio': 1.5}),
        ('弱信号', 'weak_signal', {'trend_strength': 0.50, 'volatility_ratio': 1.0}),
        ('风控否决', 'risk_veto', {'trend_strength': 0.90, 'volatility_ratio': 0.8}),
    ]
    
    results = []
    
    for scenario_name, scenario_key, market_data in test_scenarios:
        logger.info(f"\n{'─'*80}")
        logger.info(f"📊 测试场景: {scenario_name}")
        logger.info(f"{'─'*80}")
        
        signals = generate_test_signals(scenario_key)
        
        # 新引擎测试
        logger.info("\n🆕 WeightedFusionEngine:")
        try:
            new_decision = weighted_engine.fuse_signals(signals, market_data)
            logger.info(f"   决策: {new_decision.decision.name}")
            logger.info(f"   置信度: {new_decision.confidence:.2%}")
            logger.info(f"   推理: {new_decision.reasoning[:100]}...")
        except Exception as e:
            logger.error(f"   ❌ 新引擎失败: {e}")
            new_decision = None
        
        # 旧引擎测试（可能失败，忽略）
        logger.info("\n🔙 DecisionFusionEngine (旧):")
        try:
            old_decision = old_engine.fuse_signals(signals, market_data)
            if old_decision:
                logger.info(f"   决策: {old_decision.decision.name}")
                logger.info(f"   置信度: {old_decision.confidence:.2%}")
            else:
                logger.warning("   ⚠️ 旧引擎返回None")
                old_decision = type('obj', (object,), {'decision': type('dec', (object,), {'name': 'ERROR'})(), 'confidence': 0})()
        except Exception as e:
            logger.warning(f"   ⚠️ 旧引擎失败: {e}，跳过对比")
            old_decision = type('obj', (object,), {'decision': type('dec', (object,), {'name': 'ERROR'})(), 'confidence': 0})()
        
        # 记录结果
        results.append({
            'scenario': scenario_name,
            'new_decision': new_decision.decision.name,
            'new_confidence': new_decision.confidence,
            'old_decision': old_decision.decision.name,
            'old_confidence': old_decision.confidence,
            'match': new_decision.decision == old_decision.decision
        })
    
    # 统计汇总
    logger.info(f"\n{'='*80}")
    logger.info("📈 回测结果汇总")
    logger.info(f"{'='*80}")
    
    trade_count_new = sum(1 for r in results if r['new_decision'] != 'HOLD')
    trade_count_old = sum(1 for r in results if r['old_decision'] != 'HOLD')
    match_count = sum(1 for r in results if r['match'])
    
    logger.info(f"\n新引擎 (WeightedFusionEngine):")
    logger.info(f"   交易信号: {trade_count_new}/{len(results)} ({trade_count_new/len(results)*100:.0f}%)")
    logger.info(f"   HOLD信号: {len(results) - trade_count_new}/{len(results)}")
    
    logger.info(f"\n旧引擎 (DecisionFusionEngine):")
    logger.info(f"   交易信号: {trade_count_old}/{len(results)} ({trade_count_old/len(results)*100:.0f}%)")
    logger.info(f"   HOLD信号: {len(results) - trade_count_old}/{len(results)}")
    
    logger.info(f"\n一致性: {match_count}/{len(results)} ({match_count/len(results)*100:.0f}%)")
    
    # 详细对比表
    logger.info(f"\n{'─'*80}")
    logger.info("详细对比:")
    logger.info(f"{'─'*80}")
    logger.info(f"{'场景':<12} {'新引擎':<8} {'新置信度':<10} {'旧引擎':<8} {'旧置信度':<10} {'一致'}")
    logger.info(f"{'─'*80}")
    
    for r in results:
        logger.info(
            f"{r['scenario']:<12} "
            f"{r['new_decision']:<8} "
            f"{r['new_confidence']:<10.2%} "
            f"{r['old_decision']:<8} "
            f"{r['old_confidence']:<10.2%} "
            f"{'✅' if r['match'] else '❌'}"
        )
    
    # 引擎统计
    logger.info(f"\n{'='*80}")
    logger.info("📊 WeightedFusionEngine 统计:")
    logger.info(f"{'='*80}")
    stats = weighted_engine.get_stats()
    for key, value in stats.items():
        logger.info(f"   {key}: {value}")
    
    logger.info(f"\n{'='*80}")
    logger.info("✅ 回测完成!")
    logger.info(f"{'='*80}")
    
    return results


if __name__ == '__main__':
    # 配置日志
    logger.remove()
    logger.add(sys.stderr, level="INFO", format="<green>{time:HH:mm:ss}</green> | <level>{message}</level>")
    
    # 运行回测
    results = test_weighted_fusion()
    
    # 输出结论
    print("\n" + "="*80)
    print("💡 结论:")
    print("="*80)
    
    trade_rate_new = sum(1 for r in results if r['new_decision'] != 'HOLD') / len(results)
    trade_rate_old = sum(1 for r in results if r['old_decision'] != 'HOLD') / len(results)
    
    print(f"\n1. 信号频率提升: {(trade_rate_new - trade_rate_old) * 100:+.0f}%")
    print(f"   新引擎: {trade_rate_new*100:.0f}% 交易信号")
    print(f"   旧引擎: {trade_rate_old*100:.0f}% 交易信号")
    
    if trade_rate_new > trade_rate_old:
        print("\n✅ 新引擎更适合日内交易（信号更多）")
    else:
        print("\n⚠️  新引擎信号频率未提升，需调整参数")
    
    print("\n2. 关键优势:")
    print("   ✓ 加权投票机制（核心技术面40% + 基本面35%）")
    print("   ✓ 动态阈值策略（0.25-0.40，适应市场状态）")
    print("   ✓ HOLD Agent不干扰决策")
    print("   ✓ 风控一票否决机制")
    
    print("\n3. 建议:")
    print("   • 观察实盘表现1周")
    print("   • 根据胜率调整阈值参数")
    print("   • 监控每日信号数量是否达到5-10个目标")
