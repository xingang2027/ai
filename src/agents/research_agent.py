"""
Research Agent - 研究助手智能体

使用 Tavily Search 提供市场研究和问答能力
"""

from src.agents.base_agent import BaseAgent
from src.agents.signal_types import TradingSignal
from src.utils.tavily_search import TavilySearchTool
from loguru import logger
from datetime import datetime
from typing import Optional
import json
import os


class ResearchAgent(BaseAgent):
    """
    研究助手智能体
    
    功能:
    - 回答交易相关问题
    - 生成市场分析报告
    - 搜索策略优化方案
    - 提供教育内容
    """
    
    def __init__(self):
        super().__init__("ResearchAgent")
        
        # 初始化 Tavily 搜索工具
        self.search_tool = None
        
        try:
            # 尝试从配置文件读取 API Key
            config_file = 'config/trading_config.yaml'
            if os.path.exists(config_file):
                import yaml
                with open(config_file, 'r', encoding='utf-8') as f:
                    config = yaml.safe_load(f)
                
                if 'tavily' in config and 'api_key' in config['tavily']:
                    api_key = config['tavily']['api_key']
                    max_results = config['tavily'].get('max_results', 5)
                    self.search_tool = TavilySearchTool(
                        api_key=api_key,
                        max_results=max_results
                    )
                    logger.info("✅ ResearchAgent 初始化成功 (Tavily 已配置)")
                    return
            
            # 尝试从环境变量读取
            api_key = os.getenv('TAVILY_API_KEY')
            if api_key:
                self.search_tool = TavilySearchTool(api_key=api_key)
                logger.info("✅ ResearchAgent 初始化成功 (使用环境变量)")
                return
            
            logger.warning("⚠️  Tavily API Key 未配置")
                    
        except Exception as e:
            logger.error(f"❌ ResearchAgent 初始化失败: {e}")
    
    def analyze(self, market_data: dict) -> Optional['TradingSignal']:
        """
        分析市场数据（实现 BaseAgent 抽象方法）
        
        Args:
            market_data: 市场数据字典
            
        Returns:
            交易信号（ResearchAgent 不直接生成交易信号，返回 None）
        """
        # ResearchAgent 是研究助手，不直接生成交易信号
        return None
    
    def answer_question(self, question: str, context: str = "") -> dict:
        """
        回答用户问题
        
        Args:
            question: 用户的问题
            context: 额外上下文（可选）
            
        Returns:
            答案和来源
        """
        if not self.search_tool:
            return {
                'success': False,
                'error': '搜索工具未配置，请设置 Tavily API Key'
            }
        
        logger.info(f"🔍 研究问题: {question[:100]}...")
        
        # 构建搜索查询
        query = question
        if context:
            query += f" {context}"
        
        # 执行搜索
        result = self.search_tool.cache_search(query, cache_duration_hours=12)
        
        if not result['success']:
            return {
                'success': False,
                'error': result.get('error', '搜索失败')
            }
        
        # 整理结果
        response = {
            'success': True,
            'question': question,
            'answer': result.get('answer', '未找到明确答案'),
            'sources': [],
            'from_cache': result.get('from_cache', False),
            'timestamp': datetime.now().isoformat()
        }
        
        # 添加来源
        for item in result.get('results', [])[:5]:
            response['sources'].append({
                'title': item.get('title', 'N/A'),
                'url': item.get('url', ''),
                'snippet': item.get('content', '')[:300],
                'score': item.get('score', 0)
            })
        
        logger.info(f"✅ 找到 {len(response['sources'])} 个来源")
        
        return response
    
    def generate_market_report(self, 
                               symbol: str,
                               include_technical: bool = True,
                               include_fundamental: bool = True,
                               include_sentiment: bool = True) -> dict:
        """
        生成综合市场报告
        
        Args:
            symbol: 交易品种
            include_technical: 包含技术分析
            include_fundamental: 包含基本面分析
            include_sentiment: 包含情绪分析
            
        Returns:
            完整的市场报告
        """
        if not self.search_tool:
            return {'error': '搜索工具未配置'}
        
        logger.info(f"📊 生成 {symbol} 市场报告...")
        
        report = {
            'symbol': symbol,
            'generated_at': datetime.now().isoformat(),
            'sections': []
        }
        
        # 1. 技术面分析
        if include_technical:
            tech_result = self.search_tool.cache_search(
                f"{symbol} technical analysis support resistance indicators today",
                cache_duration_hours=6
            )
            
            if tech_result['success']:
                report['sections'].append({
                    'type': 'technical_analysis',
                    'title': '技术分析',
                    'summary': tech_result.get('answer', ''),
                    'sources': tech_result.get('results', [])[:3]
                })
        
        # 2. 基本面分析
        if include_fundamental:
            fund_result = self.search_tool.search_news(
                topic="economic data central bank policy",
                symbol=symbol,
                days_back=7
            )
            
            if fund_result['success']:
                report['sections'].append({
                    'type': 'fundamental_analysis',
                    'title': '基本面分析',
                    'summary': fund_result.get('answer', ''),
                    'sources': fund_result.get('results', [])[:3]
                })
        
        # 3. 市场情绪
        if include_sentiment:
            sentiment_result = self.search_tool.get_market_sentiment(symbol)
            
            if sentiment_result['success']:
                report['sections'].append({
                    'type': 'market_sentiment',
                    'title': '市场情绪',
                    'sentiment': sentiment_result.get('sentiment', 'neutral'),
                    'summary': sentiment_result.get('answer', ''),
                    'sources': sentiment_result.get('results', [])[:3]
                })
        
        # 4. 近期事件
        events_result = self.search_tool.search_economic_events(symbol, days_ahead=7)
        
        if events_result['success']:
            report['sections'].append({
                'type': 'upcoming_events',
                'title': '即将到来的经济事件',
                'summary': events_result.get('answer', ''),
                'sources': events_result.get('results', [])[:5]
            })
        
        logger.info(f"✅ 报告生成完成，共 {len(report['sections'])} 个部分")
        
        # 保存报告
        self._save_report(report)
        
        return report
    
    def research_strategy_optimization(self, 
                                      strategy_name: str,
                                      current_performance: dict) -> dict:
        """
        研究策略优化方案
        
        Args:
            strategy_name: 策略名称
            current_performance: 当前表现数据
            
        Returns:
            优化建议
        """
        if not self.search_tool:
            return {'error': '搜索工具未配置'}
        
        logger.info(f"🔬 研究 {strategy_name} 优化方案...")
        
        # 提取性能指标
        win_rate = current_performance.get('win_rate', 0)
        avg_pnl = current_performance.get('avg_pnl', 0)
        max_dd = current_performance.get('max_drawdown', 0)
        
        # 构建搜索查询
        query = f"""
        {strategy_name} trading strategy optimization 
        improve win rate reduce drawdown 
        parameter tuning best practices
        """
        
        result = self.search_tool.search_research(strategy_name)
        
        if not result['success']:
            return {'error': result.get('error', '搜索失败')}
        
        # 整理优化建议
        recommendations = {
            'strategy': strategy_name,
            'current_performance': current_performance,
            'research_summary': result.get('answer', ''),
            'suggestions': [],
            'sources': [],
            'timestamp': datetime.now().isoformat()
        }
        
        # 从搜索结果中提取建议
        for item in result.get('results', [])[:5]:
            content = item.get('content', '')
            
            # 简单的关键词提取（可以进一步优化）
            if any(kw in content.lower() for kw in ['parameter', 'optimize', 'improve']):
                recommendations['suggestions'].append({
                    'title': item.get('title', ''),
                    'url': item.get('url', ''),
                    'snippet': content[:400]
                })
        
        recommendations['sources'] = result.get('results', [])[:3]
        
        logger.info(f"✅ 找到 {len(recommendations['suggestions'])} 条优化建议")
        
        return recommendations
    
    def get_trading_education(self, topic: str) -> dict:
        """
        获取交易教育内容
        
        Args:
            topic: 学习主题
            
        Returns:
            教育资源
        """
        if not self.search_tool:
            return {'error': '搜索工具未配置'}
        
        query = f"{topic} trading tutorial guide beginner explanation"
        
        result = self.search_tool.search(
            query=query,
            max_results=7,
            search_depth="advanced"
        )
        
        if not result['success']:
            return {'error': result.get('error', '搜索失败')}
        
        return {
            'topic': topic,
            'explanation': result.get('answer', ''),
            'resources': [
                {
                    'title': item.get('title', ''),
                    'url': item.get('url', ''),
                    'type': 'article'
                }
                for item in result.get('results', [])[:5]
            ],
            'timestamp': datetime.now().isoformat()
        }
    
    def _save_report(self, report: dict):
        """保存报告到文件"""
        try:
            os.makedirs('data/reports', exist_ok=True)
            
            filename = f"data/reports/market_report_{report['symbol']}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
            
            with open(filename, 'w', encoding='utf-8') as f:
                json.dump(report, f, ensure_ascii=False, indent=2)
            
            logger.info(f"💾 报告已保存: {filename}")
        except Exception as e:
            logger.error(f"❌ 保存报告失败: {e}")
    
    def get_status(self) -> dict:
        """获取智能体状态"""
        return {
            'name': self.name,
            'status': 'active' if self.search_tool else 'inactive',
            'tavily_configured': self.search_tool is not None,
            'capabilities': [
                'answer_questions',
                'generate_market_reports',
                'research_strategy_optimization',
                'provide_trading_education'
            ]
        }


# ============================================
# 测试代码
# ============================================

if __name__ == '__main__':
    print("="*80)
    print("🧪 Research Agent 测试")
    print("="*80)
    
    agent = ResearchAgent()
    
    if not agent.search_tool:
        print("\n⚠️  Tavily 未配置，跳过测试")
        print("   请设置 TAVILY_API_KEY 环境变量")
        exit(0)
    
    # 测试1: 问答
    print("\n❓ 测试1: 回答问题")
    result = agent.answer_question("黄金价格未来走势如何？")
    
    if result['success']:
        print(f"✅ 答案: {result['answer'][:200]}...")
        print(f"   来源数: {len(result['sources'])}")
    else:
        print(f"❌ 失败: {result['error']}")
    
    # 测试2: 市场报告
    print("\n\n📊 测试2: 生成市场报告")
    report = agent.generate_market_report("XAUUSD")
    
    if 'error' not in report:
        print(f"✅ 报告生成完成")
        print(f"   章节数: {len(report['sections'])}")
        for section in report['sections']:
            print(f"   - {section['title']}")
    else:
        print(f"❌ 失败: {report['error']}")
    
    # 测试3: 策略研究
    print("\n\n🔬 测试3: 策略优化研究")
    research = agent.research_strategy_optimization(
        "trend_following",
        {'win_rate': 0.45, 'avg_pnl': 25.5, 'max_drawdown': 0.15}
    )
    
    if 'error' not in research:
        print(f"✅ 找到 {len(research['suggestions'])} 条建议")
        print(f"   摘要: {research['research_summary'][:200]}...")
    else:
        print(f"❌ 失败: {research['error']}")
    
    print("\n" + "="*80)
    print("✅ 测试完成")
    print("="*80)
