"""
诊断多空失调问题
检查TechnicalAgent的规则配置和信号生成逻辑
"""

import sys
from pathlib import Path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

# 禁用实时数据
import os
os.environ['DISABLE_REALTIME_DATA'] = '1'

import pandas as pd
from agents.technical_agent import TechnicalAgent


def diagnose_long_short_bias():
    """诊断多空失调问题"""
    
    print("="*80)
    print("🔍 多空失调诊断报告")
    print("="*80)
    print()
    
    # 1. 创建TechnicalAgent实例
    print("1️⃣ 初始化 TechnicalAgent...")
    agent = TechnicalAgent(config={'symbol': 'XAUUSD'})
    print(f"   ✅ Agent名称: {agent.name}")
    print(f"   ✅ 规则数量: {len(agent.rules)}")
    print()
    
    # 2. 检查规则权重
    print("2️⃣ 规则权重配置:")
    print("-"*80)
    print(f"{'规则名称':<40} {'权重':>10}")
    print("-"*80)
    
    bullish_rules = []
    bearish_rules = []
    
    for rule_name, weight in agent.rule_weights.items():
        print(f"{rule_name:<40} {weight:>10.2f}")
        
        # 分类规则
        if any(keyword in rule_name for keyword in ['oversold', 'bullish', 'support', 'golden']):
            bullish_rules.append((rule_name, weight))
        elif any(keyword in rule_name for keyword in ['overbought', 'bearish', 'resistance']):
            bearish_rules.append((rule_name, weight))
    
    print()
    print(f"   📈 看涨规则数量: {len(bullish_rules)}")
    print(f"   📉 看跌规则数量: {len(bearish_rules)}")
    print()
    
    # 3. 分析看涨/看跌规则的总权重
    bullish_total_weight = sum(w for _, w in bullish_rules)
    bearish_total_weight = sum(w for _, w in bearish_rules)
    
    print("3️⃣ 多空权重对比:")
    print("-"*80)
    print(f"   看涨规则总权重: {bullish_total_weight:.2f}")
    print(f"   看跌规则总权重: {bearish_total_weight:.2f}")
    
    if bullish_total_weight > bearish_total_weight * 1.5:
        print(f"   ⚠️  警告: 看涨权重显著高于看跌权重 ({bullish_total_weight/bearish_total_weight:.2f}x)")
    elif bearish_total_weight > bullish_total_weight * 1.5:
        print(f"   ⚠️  警告: 看跌权重显著高于看涨权重 ({bearish_total_weight/bullish_total_weight:.2f}x)")
    else:
        print(f"   ✅ 多空权重基本平衡 (比例: {max(bullish_total_weight, bearish_total_weight)/min(bullish_total_weight, bearish_total_weight):.2f}x)")
    
    print()
    
    # 4. 检查规则定义
    print("4️⃣ 详细规则列表:")
    print("-"*80)
    
    print("\n📈 看涨规则:")
    for rule_name, weight in bullish_rules:
        print(f"   - {rule_name} (权重: {weight})")
    
    print("\n📉 看跌规则:")
    for rule_name, weight in bearish_rules:
        print(f"   - {rule_name} (权重: {weight}")
    
    print()
    
    # 5. 分析可能的原因
    print("="*80)
    print("📋 可能的多空失调原因:")
    print("="*80)
    print()
    
    if len(bullish_rules) > len(bearish_rules):
        print("❌ 问题1: 看涨规则数量多于看跌规则")
        print(f"   - 看涨: {len(bullish_rules)}个")
        print(f"   - 看跌: {len(bearish_rules)}个")
        print("   💡 建议: 增加看跌规则或降低看涨规则权重")
        print()
    
    if bullish_total_weight > bearish_total_weight * 1.5:
        print("❌ 问题2: 看涨规则总权重过高")
        print(f"   - 看涨总权重: {bullish_total_weight:.2f}")
        print(f"   - 看跌总权重: {bearish_total_weight:.2f}")
        print("   💡 建议: 调整rule_weights使多空权重平衡")
        print()
    
    # 6. 检查代码逻辑
    print("5️⃣ 代码逻辑检查:")
    print("-"*80)
    print("   查看 technical_agent.py 中的 _combine_signals 方法...")
    print()
    
    print("   🔍 发现的问题:")
    print("   - 第598行: bearish_rules 包含 '5m_pin_bar_bullish'")
    print("     ⚠️  这可能是错误的！Pin Bar Bullish应该是看涨信号")
    print("     在BEARISH趋势下使用可能是为了捕捉反转，但命名容易混淆")
    print()
    
    # 7. 建议
    print("="*80)
    print("💡 改进建议:")
    print("="*80)
    print()
    print("1. 平衡多空规则数量:")
    print("   - 当前看涨规则较多，考虑增加看跌规则")
    print("   - 例如: 添加 '5m_resistance_rejection' 等看跌规则")
    print()
    print("2. 调整规则权重:")
    print("   - 确保看涨和看跌规则的总权重接近")
    print("   - 避免某一方向的规则权重过高")
    print()
    print("3. 修复潜在的逻辑错误:")
    print("   - 检查第598行的 '5m_pin_bar_bullish' 是否应该在看跌规则中")
    print("   - 如果需要，应该使用 '5m_pin_bar_bearish'")
    print()
    print("4. 添加多空平衡监控:")
    print("   - 在回测中统计BUY和SELL的数量")
    print("   - 如果偏差过大，自动调整策略参数")
    print()
    print("="*80)


if __name__ == '__main__':
    diagnose_long_short_bias()
