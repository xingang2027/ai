"""
基本面分析 Agent（简化版）
基于手动配置的经济事件和简单规则

职责:
- 跟踪重大经济事件
- 判断宏观倾向（鸽派/鹰派）
- 评估对黄金的影响
"""

from typing import Dict, Optional, List
from datetime import datetime, timedelta
import logging

try:
    from loguru import logger
except ImportError:
    logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
    logger = logging.getLogger(__name__)

from .base_agent import RuleBasedAgent
from .signal_types import TradingSignal, SignalType, create_signal

# 导入增强版基本面数据获取器（多数据源 + 改进情绪分析）
from src.utils.enhanced_fundamental_data import EnhancedFundamentalData


class FundamentalAgent(RuleBasedAgent):
    """
    基本面分析智能体（简化版）
    
    初期实现:
    - 手动配置重大事件
    - 基于规则的判断
    - 低置信度输出
    """
    
    def __init__(self, config: Optional[Dict] = None):
        super().__init__("FundamentalAgent", config)
        
        # 初始化增强版基本面数据获取器（多数据源 + 智能降级）
        self.data_fetcher = EnhancedFundamentalData()
        logger.info("🚀 集成增强版基本面数据源（9 个数据源 + 改进情绪分析）")
        logger.info("✅ 智能降级策略：自动切换最佳可用数据源")
        
        # 重大经济事件日历（从 API 获取或手动配置）
        self.events = self._load_events()
        
        # 多空判断规则
        self._init_rules()
        
        logger.info("📈 FundamentalAgent 初始化完成（简化版）")
    
    def _load_events(self) -> List[Dict]:
        """加载经济事件（优先从 API 获取）"""
        try:
            logger.info("📅 尝试从 API 获取经济日历...")
            
            # 从免费 API 获取经济日历
            calendar_data = self.data_fetcher.get_economic_calendar()
            
            if calendar_data and 'upcoming_events' in calendar_data:
                events = calendar_data['upcoming_events']
                logger.info(f"✅ 从 API 获取到 {len(events)} 个经济事件")
                
                # 转换格式，保持兼容性
                formatted_events = []
                for event in events:
                    formatted_events.append({
                        'date': event.get('date', ''),
                        'event': event.get('event', ''),
                        'impact': event.get('impact', 'MEDIUM').upper(),
                        'forecast': event.get('forecast', ''),
                        'previous': event.get('previous', '')
                    })
                
                return formatted_events
            
        except Exception as e:
            logger.warning(f"⚠️ 从 API 获取经济日历失败：{e}")
            logger.info("📝 使用备用经济事件列表")
        
        # 备用方案：手动配置近期重要事件
        logger.info("📝 使用手动配置的经济事件")
        return [
            {
                'date': '2026-04-15',
                'event': 'CPI (Consumer Price Index)',
                'impact': 'HIGH',
                'forecast': '+3.2%',
                'previous': '+3.5%'
            },
            {
                'date': '2026-04-20',
                'event': 'Retail Sales',
                'impact': 'MEDIUM',
                'forecast': '+0.3%',
                'previous': '+0.6%'
            },
            {
                'date': '2026-05-01',
                'event': 'Non-Farm Payrolls (NFP)',
                'impact': 'HIGH',
                'forecast': '+190K',
                'previous': '+275K'
            },
            {
                'date': '2026-05-03',
                'event': 'FOMC Meeting',
                'impact': 'HIGH',
                'description': '美联储议息会议'
            }
        ]
    
    def _init_rules(self):
        """初始化规则"""
        
        def check_nfp_weak(data: Dict) -> bool:
            """规则 1: 非农数据疲软（利好黄金）"""
            nfp_actual = data.get('nfp_actual')
            nfp_forecast = data.get('nfp_forecast', 200)
            
            if nfp_actual and nfp_actual < nfp_forecast - 50:
                return True
            return False
        
        def check_inflation_cooling(data: Dict) -> bool:
            """规则 2: 通胀降温（可能利好黄金）"""
            cpi_current = data.get('cpi_current', 3.2)
            cpi_previous = data.get('cpi_previous', 3.5)
            
            if cpi_current < cpi_previous:
                return True
            return False
        
        def check_rate_cut_expectation(data: Dict) -> bool:
            """规则 3: 降息预期（利好黄金）"""
            fed_funds_rate = data.get('fed_funds_rate', 5.25)
            market_expectation = data.get('market_expectation', 'hold')
            
            if market_expectation == 'cut' or fed_funds_rate > 5.0:
                return True
            return False
        
        # 添加规则
        self.add_rule('weak_nfp', check_nfp_weak, weight=1.5)
        self.add_rule('cooling_inflation', check_inflation_cooling, weight=1.5)
        self.add_rule('rate_cut_exp', check_rate_cut_expectation, weight=2.0)
    
    def analyze(self, market_data: Optional[Dict] = None) -> Optional[TradingSignal]:
        """
        分析基本面（集成免费 API 数据）
        
        Args:
            market_data: 包含经济数据的字典
        
        Returns:
            TradingSignal
        """
        try:
            # 1. 获取实时基本面数据（使用免费 API）
            logger.info("🔍 获取实时基本面数据...")
            fundamental_data = self.data_fetcher.get_all_fundamental_data()
            
            # 合并数据
            if fundamental_data:
                # 将 API 数据合并到 market_data
                if market_data is None:
                    market_data = {}
                
                # 添加经济数据
                if fundamental_data.get('economic_data'):
                    market_data['fundamental'] = fundamental_data['economic_data']
                
                # 添加新闻情绪
                if fundamental_data.get('news_sentiment'):
                    market_data['news_sentiment'] = fundamental_data['news_sentiment']
                
                # 添加经济日历
                if fundamental_data.get('economic_calendar'):
                    # 更新事件列表
                    upcoming = fundamental_data['economic_calendar'].get('upcoming_events', [])
                    if upcoming:
                        self.events = []
                        for event in upcoming:
                            self.events.append({
                                'date': event.get('date', ''),
                                'event': event.get('event', ''),
                                'impact': event.get('impact', 'MEDIUM').upper(),
                                'forecast': event.get('forecast', ''),
                                'previous': event.get('previous', '')
                            })
                        logger.info(f"✅ 更新了 {len(upcoming)} 个经济事件")
            
            # 2. 检查是否有重大事件临近
            upcoming_events = self._get_upcoming_events(hours=48)
            
            if upcoming_events:
                event_names = [e['event'] for e in upcoming_events]
                logger.warning(f"⚠️ 重大事件前保持谨慎：{', '.join(event_names)}")
                
                return create_signal(
                    agent_name=self.name,
                    signal='hold',
                    confidence=0.8,
                    reasoning=f"重大事件临近：{', '.join(event_names)}"
                )
            
            # 3. 评估当前数据
            if not market_data:
                logger.debug("🤔 无基本面数据，返回中性观点")
                return create_signal(
                    agent_name=self.name,
                    signal='hold',
                    confidence=0.3,
                    reasoning="无可用数据"
                )
            
            # 4. 评估规则
            rule_results = self.evaluate_rules(market_data)
            
            bullish_rules = [
                'weak_nfp',
                'cooling_inflation',
                'rate_cut_exp'
            ]
            bearish_rules = []  # 暂无明确的看跌规则
            
            signal, confidence, reasoning = self.calculate_signal_from_rules(
                rule_results,
                bullish_rules,
                bearish_rules
            )
            
            # 5. 降低置信度（基本面分析通常不太确定）
            confidence *= 0.7
            
            # 6. 创建信号
            macro_bias = 'DOVISH' if signal == SignalType.BUY else ('BEARISH' if signal == SignalType.SELL else 'NEUTRAL')
            
            final_signal = create_signal(
                agent_name=self.name,
                signal=signal.name.lower(),
                confidence=confidence,
                reasoning=f"{reasoning} | 宏观倾向：{macro_bias}",
                metadata={
                    'macro_bias': macro_bias,
                    'upcoming_events': upcoming_events,
                    'triggered_rules': [k for k, v in rule_results.items() if v],
                    'data_sources': {
                        'economic_data': '✅' if fundamental_data and fundamental_data.get('economic_data') else '⚠️',
                        'news_sentiment': '✅' if fundamental_data and fundamental_data.get('news_sentiment') else '⚠️',
                        'economic_calendar': '✅' if fundamental_data and fundamental_data.get('economic_calendar') else '⚠️'
                    }
                }
            )
            
            self.last_signal = final_signal
            self.last_analysis_time = datetime.now()
            
            logger.info(f"📈 {final_signal}")
            return final_signal
            
        except Exception as e:
            logger.error(f"FundamentalAgent 分析失败：{e}")
            import traceback
            traceback.print_exc()
            return None
    
    def _get_upcoming_events(self, hours: int = 24) -> List[Dict]:
        """
        获取未来 N 小时内的重大事件
        
        Args:
            hours: 时间范围（小时）
        
        Returns:
            List[Dict]: 事件列表
        """
        now = datetime.now()
        cutoff = now + timedelta(hours=hours)
        
        upcoming = []
        
        for event in self.events:
            try:
                event_date = datetime.strptime(event['date'], '%Y-%m-%d')
                
                if now <= event_date <= cutoff:
                    if event.get('impact') in ['HIGH', 'MEDIUM']:
                        upcoming.append(event)
            except:
                continue
        
        return upcoming
    
    def update_events(self, new_events: List[Dict]):
        """更新事件列表"""
        self.events.extend(new_events)
        logger.info(f"更新了 {len(new_events)} 个经济事件")
    
    def get_economic_calendar(self) -> str:
        """获取经济日历文本"""
        text = "📅 经济日历:\n\n"
        
        for event in sorted(self.events, key=lambda x: x.get('date', '')):
            date = event.get('date', 'Unknown')
            name = event.get('event', 'Unknown')
            impact = event.get('impact', '')
            
            impact_emoji = '🔴' if impact == 'HIGH' else ('🟡' if impact == 'MEDIUM' else '🟢')
            
            text += f"{date} {impact_emoji} {name}\n"
            
            if 'forecast' in event:
                text += f"   预测：{event['forecast']}\n"
            if 'previous' in event:
                text += f"   前值：{event['previous']}\n"
            
            text += "\n"
        
        return text
