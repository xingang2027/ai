"""
Self-Improving Agent 增强模块 - Tavily 研究集成

为自我改进智能体添加策略研究和优化能力
"""

from src.agents.base_agent import BaseAgent
from src.agents.research_agent import ResearchAgent
from loguru import logger
from datetime import datetime
import json
import os


class EnhancedSelfImprovingAgent:
    """
    增强的自我改进智能体
    
    在原有自我学习能力基础上，添加：
    - 外部策略研究
    - 最佳实践学习
    - 参数优化建议
    - 市场适应性分析
    """
    
    def __init__(self, original_agent=None):
        """
        初始化增强代理
        
        Args:
            original_agent: 原始的 Self-Improving Agent 实例（可选）
        """
        self.name = "EnhancedSelfImprovingAgent"
        self.original_agent = original_agent
        self.research_agent = None
        
        # 初始化研究代理
        self._initialize_research_agent()
        
        # 研究历史记录
        self.research_history = []
        self.max_history_size = 100
        
        logger.info("✅ EnhancedSelfImprovingAgent 初始化完成")
    
    def _initialize_research_agent(self):
        """初始化研究代理"""
        try:
            self.research_agent = ResearchAgent()
            
            if self.research_agent.search_tool:
                logger.info("✅ Research Agent 已配置，研究功能可用")
            else:
                logger.warning("⚠️  Research Agent 未配置 Tavily，研究功能受限")
                
        except Exception as e:
            logger.error(f"❌ 初始化 Research Agent 失败: {e}")
            self.research_agent = None
    
    def research_strategy_improvement(self, strategy_id: str, 
                                     performance_data: dict) -> dict:
        """
        研究策略改进方案
        
        Args:
            strategy_id: 策略ID
            performance_data: 当前性能数据
            
        Returns:
            改进建议和研究结果
        """
        logger.info(f"🔬 开始研究策略改进: {strategy_id}")
        
        if not self.research_agent or not self.research_agent.search_tool:
            logger.warning("⚠️  研究工具未配置，返回空建议")
            return {
                'status': 'unavailable',
                'reason': 'Tavily 搜索工具未配置'
            }
        
        # 获取策略信息
        strategy_name = self._get_strategy_name(strategy_id)
        
        # 执行研究
        research_result = self.research_agent.research_strategy_optimization(
            strategy_name=strategy_name,
            current_performance=performance_data
        )
        
        if 'error' in research_result:
            logger.error(f"❌ 研究失败: {research_result['error']}")
            return {
                'status': 'failed',
                'error': research_result['error']
            }
        
        # 整理改进建议
        improvement_plan = {
            'status': 'success',
            'strategy_id': strategy_id,
            'strategy_name': strategy_name,
            'current_performance': performance_data,
            'research_summary': research_result.get('research_summary', ''),
            'suggestions': research_result.get('suggestions', []),
            'actionable_items': [],
            'timestamp': datetime.now().isoformat()
        }
        
        # 生成可执行的改进项
        improvement_plan['actionable_items'] = self._generate_action_items(
            strategy_id,
            performance_data,
            research_result
        )
        
        # 保存研究历史
        self._save_research_history(improvement_plan)
        
        logger.info(f"✅ 研究完成，生成 {len(improvement_plan['actionable_items'])} 个改进项")
        
        return improvement_plan
    
    def research_market_adaptation(self, symbol: str, 
                                  current_regime: str) -> dict:
        """
        研究市场适应性策略
        
        Args:
            symbol: 交易品种
            current_regime: 当前市场状态
            
        Returns:
            适应性建议
        """
        logger.info(f"🌍 研究 {symbol} 在 {current_regime} 市场的适应策略...")
        
        if not self.research_agent or not self.research_agent.search_tool:
            return {'status': 'unavailable'}
        
        # 搜索特定市场条件下的最佳策略
        query = f"{symbol} trading strategy {current_regime} market conditions best practices"
        
        result = self.research_agent.search_tool.search_research(
            strategy_name=f"{symbol} {current_regime}",
            market_condition=current_regime
        )
        
        if not result['success']:
            return {
                'status': 'failed',
                'error': result.get('error', '搜索失败')
            }
        
        adaptation_plan = {
            'status': 'success',
            'symbol': symbol,
            'market_regime': current_regime,
            'summary': result.get('answer', ''),
            'recommended_strategies': [],
            'parameter_adjustments': [],
            'risk_considerations': [],
            'sources': result.get('results', [])[:5],
            'timestamp': datetime.now().isoformat()
        }
        
        # 提取推荐策略
        for item in result.get('results', [])[:3]:
            content = item.get('content', '')
            
            # 简单提取策略名称
            strategies = self._extract_strategy_names(content)
            adaptation_plan['recommended_strategies'].extend(strategies)
        
        # 去重
        adaptation_plan['recommended_strategies'] = list(
            set(adaptation_plan['recommended_strategies'])
        )
        
        logger.info(f"✅ 找到 {len(adaptation_plan['recommended_strategies'])} 个推荐策略")
        
        return adaptation_plan
    
    def research_risk_management(self, symbol: str, 
                                recent_losses: float = 0) -> dict:
        """
        研究风险管理改进方案
        
        Args:
            symbol: 交易品种
            recent_losses: 最近亏损金额
            
        Returns:
            风险管理建议
        """
        logger.info(f"🛡️  研究 {symbol} 风险管理方案...")
        
        if not self.research_agent or not self.research_agent.search_tool:
            return {'status': 'unavailable'}
        
        # 根据亏损情况调整搜索重点
        if recent_losses > 0:
            query = f"{symbol} risk management stop loss position sizing recovery strategy"
        else:
            query = f"{symbol} risk management best practices position sizing"
        
        result = self.research_agent.search_tool.search(query, max_results=7)
        
        if not result['success']:
            return {
                'status': 'failed',
                'error': result.get('error', '搜索失败')
            }
        
        risk_plan = {
            'status': 'success',
            'symbol': symbol,
            'recent_losses': recent_losses,
            'summary': result.get('answer', ''),
            'recommendations': [],
            'position_sizing_rules': [],
            'stop_loss_strategies': [],
            'sources': result.get('results', [])[:5],
            'timestamp': datetime.now().isoformat()
        }
        
        # 提取建议
        for item in result.get('results', [])[:5]:
            content = item.get('content', '')
            
            # 提取仓位管理建议
            if any(kw in content.lower() for kw in ['position size', 'lot size', 'risk per trade']):
                risk_plan['position_sizing_rules'].append({
                    'source': item.get('title', ''),
                    'snippet': content[:300]
                })
            
            # 提取止损策略
            if any(kw in content.lower() for kw in ['stop loss', 'trailing stop', 'exit strategy']):
                risk_plan['stop_loss_strategies'].append({
                    'source': item.get('title', ''),
                    'snippet': content[:300]
                })
        
        logger.info(f"✅ 找到 {len(risk_plan['position_sizing_rules'])} 条仓位建议, "
                   f"{len(risk_plan['stop_loss_strategies'])} 条止损建议")
        
        return risk_plan
    
    def generate_learning_report(self, period_days: int = 30) -> dict:
        """
        生成学习报告
        
        Args:
            period_days: 报告周期（天）
            
        Returns:
            学习报告
        """
        logger.info(f"📝 生成过去 {period_days} 天的学习报告...")
        
        # 获取研究历史
        recent_research = [
            r for r in self.research_history
            if (datetime.now() - datetime.fromisoformat(r['timestamp'])).days <= period_days
        ]
        
        report = {
            'period_days': period_days,
            'total_researches': len(recent_research),
            'strategies_researched': list(set(
                r.get('strategy_name', '') for r in recent_research
            )),
            'key_findings': [],
            'implemented_changes': [],
            'performance_impact': {},
            'next_steps': [],
            'timestamp': datetime.now().isoformat()
        }
        
        # 总结关键发现
        for research in recent_research[:5]:  # 最近5次研究
            report['key_findings'].append({
                'strategy': research.get('strategy_name', ''),
                'summary': research.get('research_summary', '')[:200],
                'action_items_count': len(research.get('actionable_items', []))
            })
        
        # 生成下一步建议
        if len(recent_research) == 0:
            report['next_steps'].append("开始进行首次策略研究")
        else:
            report['next_steps'].append("继续监控已实施改进的效果")
            report['next_steps'].append("研究表现不佳的策略")
            report['next_steps'].append("探索新的市场适应性策略")
        
        logger.info(f"✅ 学习报告生成完成")
        
        return report
    
    def _get_strategy_name(self, strategy_id: str) -> str:
        """
        获取策略名称
        
        Args:
            strategy_id: 策略ID
            
        Returns:
            策略名称
        """
        # 策略ID到名称的映射
        strategy_map = {
            'trend_following': 'trend following',
            'mean_reversion': 'mean reversion',
            'breakout': 'breakout trading',
            'conservative': 'conservative trading',
            'scalping': 'scalping strategy',
            'momentum': 'momentum trading',
            'grid_trading': 'grid trading',
            'news_trading': 'news trading',
            'swing_trading': 'swing trading',
            'hedging': 'hedging strategy'
        }
        
        return strategy_map.get(strategy_id, strategy_id)
    
    def _generate_action_items(self, strategy_id: str, 
                              performance_data: dict,
                              research_result: dict) -> list:
        """
        生成可执行的改进项
        
        Args:
            strategy_id: 策略ID
            performance_data: 性能数据
            research_result: 研究结果
            
        Returns:
            改进项列表
        """
        action_items = []
        
        # 基于性能问题生成改进项
        win_rate = performance_data.get('win_rate', 0)
        avg_pnl = performance_data.get('avg_pnl', 0)
        max_dd = performance_data.get('max_drawdown', 0)
        
        # 低胜率改进
        if win_rate < 0.45:
            action_items.append({
                'type': 'parameter_tuning',
                'priority': 'high',
                'description': '提高胜率：调整入场条件或过滤信号',
                'suggestion': '考虑增加确认指标或收紧入场条件',
                'source': 'performance_analysis'
            })
        
        # 大回撤改进
        if max_dd > 0.15:
            action_items.append({
                'type': 'risk_management',
                'priority': 'high',
                'description': '降低最大回撤：优化止损策略',
                'suggestion': '考虑使用追踪止损或动态止损',
                'source': 'performance_analysis'
            })
        
        # 从研究结果中提取建议
        for suggestion in research_result.get('suggestions', [])[:3]:
            action_items.append({
                'type': 'research_based',
                'priority': 'medium',
                'description': suggestion.get('title', ''),
                'suggestion': suggestion.get('snippet', '')[:200],
                'source': suggestion.get('url', ''),
                'requires_testing': True
            })
        
        return action_items
    
    def _extract_strategy_names(self, content: str) -> list:
        """
        从文本中提取策略名称
        
        Args:
            content: 文本内容
            
        Returns:
            策略名称列表
        """
        strategies = []
        
        # 常见策略关键词
        strategy_keywords = [
            'trend following', 'mean reversion', 'breakout',
            'momentum', 'scalping', 'swing trading',
            'grid trading', 'hedging', 'carry trade',
            'price action', 'support resistance'
        ]
        
        content_lower = content.lower()
        
        for keyword in strategy_keywords:
            if keyword in content_lower:
                strategies.append(keyword)
        
        return strategies
    
    def _save_research_history(self, research_result: dict):
        """
        保存研究历史
        
        Args:
            research_result: 研究结果
        """
        self.research_history.append(research_result)
        
        # 限制历史记录大小
        if len(self.research_history) > self.max_history_size:
            self.research_history = self.research_history[-self.max_history_size:]
        
        # 保存到文件
        try:
            os.makedirs('data/research_history', exist_ok=True)
            
            history_file = 'data/research_history/history.json'
            with open(history_file, 'w', encoding='utf-8') as f:
                json.dump(self.research_history, f, ensure_ascii=False, indent=2)
                
        except Exception as e:
            logger.error(f"❌ 保存研究历史失败: {e}")
    
    def get_status(self) -> dict:
        """获取增强代理状态"""
        return {
            'name': self.name,
            'status': 'active',
            'research_agent_configured': (
                self.research_agent is not None and 
                self.research_agent.search_tool is not None
            ),
            'research_history_size': len(self.research_history),
            'capabilities': [
                'strategy_improvement_research',
                'market_adaptation_analysis',
                'risk_management_research',
                'learning_report_generation'
            ]
        }


# ============================================
# 测试代码
# ============================================

if __name__ == '__main__':
    print("="*80)
    print("🧪 EnhancedSelfImprovingAgent 测试")
    print("="*80)
    
    agent = EnhancedSelfImprovingAgent()
    
    if not agent.research_agent or not agent.research_agent.search_tool:
        print("\n⚠️  Tavily 未配置，跳过测试")
        print("   请设置 TAVILY_API_KEY 环境变量")
        exit(0)
    
    # 测试1: 策略改进研究
    print("\n🔬 测试1: 趋势跟踪策略改进研究")
    perf_data = {
        'win_rate': 0.42,
        'avg_pnl': 15.5,
        'max_drawdown': 0.18,
        'total_trades': 50
    }
    
    result = agent.research_strategy_improvement("trend_following", perf_data)
    
    if result['status'] == 'success':
        print(f"✅ 研究完成")
        print(f"   改进项数: {len(result['actionable_items'])}")
        print(f"   摘要: {result['research_summary'][:200]}...")
    else:
        print(f"❌ 失败: {result.get('error', '未知错误')}")
    
    # 测试2: 市场适应性研究
    print("\n\n🌍 测试2: XAUUSD 震荡市场适应性")
    adaptation = agent.research_market_adaptation("XAUUSD", "ranging_market")
    
    if adaptation['status'] == 'success':
        print(f"✅ 研究完成")
        print(f"   推荐策略数: {len(adaptation['recommended_strategies'])}")
        print(f"   摘要: {adaptation['summary'][:200]}...")
    else:
        print(f"❌ 失败: {adaptation.get('error', '未知错误')}")
    
    # 测试3: 学习报告
    print("\n\n📝 测试3: 生成学习报告")
    report = agent.generate_learning_report(period_days=30)
    
    print(f"✅ 报告生成完成")
    print(f"   研究次数: {report['total_researches']}")
    print(f"   研究策略: {', '.join(report['strategies_researched'][:3])}")
    print(f"   下一步: {report['next_steps'][0]}")
    
    print("\n" + "="*80)
