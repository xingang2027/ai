"""
DeepSeek 品种专属分析模板

为不同交易品种定制专属的 Prompt 和分析重点
"""

from typing import Dict, Optional


# 品种专属配置
SYMBOL_TEMPLATES = {
    'XAUUSD': {
        'name': '黄金',
        'focus_areas': [
            '美联储货币政策',
            '美元指数 (DXY)',
            '地缘政治风险',
            '通胀数据 (CPI/PCE)',
            '实际利率',
            '央行购金动态'
        ],
        'key_indicators': [
            '美国10年期国债收益率',
            '联邦基金利率',
            'VIX恐慌指数',
            '黄金ETF持仓量'
        ],
        'prompt_template': """你是一位黄金市场专家。请分析以下新闻对 XAUUSD（黄金/美元）的影响。

重点关注：
- 美联储政策预期变化
- 美元指数走势
- 避险情绪
- 实际利率变化

新闻内容：
{news_text}

请以 JSON 格式输出分析结果，特别关注黄金特有的驱动因素。""",
        'sentiment_keywords': {
            'bullish': ['降息', '宽松', '避险', '通胀上升', '美元走弱', '地缘紧张'],
            'bearish': ['加息', '紧缩', '美元走强', '实际利率上升', '风险偏好'],
            'neutral': ['维持不变', '符合预期', '震荡']
        }
    },
    
    'USDJPY': {
        'name': '美元/日元',
        'focus_areas': [
            '美日利差',
            '日本央行政策',
            '美国国债收益率',
            '风险情绪',
            '干预风险'
        ],
        'key_indicators': [
            '美国10年期国债收益率',
            '日本10年期国债收益率',
            '美日利差',
            'BOJ政策利率'
        ],
        'prompt_template': """你是一位外汇市场专家。请分析以下新闻对 USDJPY（美元/日元）的影响。

重点关注：
- 美日货币政策分化
- 收益率曲线变化
- 风险情绪（Risk On/Off）
- 日本央行干预可能性

新闻内容：
{news_text}

请以 JSON 格式输出分析结果，特别关注利差和风险情绪。""",
        'sentiment_keywords': {
            'bullish': ['美债收益率上升', 'BOJ维持宽松', '风险偏好', '利差扩大'],
            'bearish': ['美债收益率下降', 'BOJ收紧', '避险情绪', '干预威胁'],
            'neutral': ['持平', '区间震荡']
        }
    },
    
    'EURUSD': {
        'name': '欧元/美元',
        'focus_areas': [
            '欧美货币政策差异',
            '欧元区经济数据',
            '美国经济数据',
            '政治风险'
        ],
        'key_indicators': [
            'ECB政策利率',
            'Fed政策利率',
            '欧元区CPI',
            '美国非农就业'
        ],
        'prompt_template': """你是一位外汇市场专家。请分析以下新闻对 EURUSD（欧元/美元）的影响。

重点关注：
- ECB vs Fed 政策立场
- 欧美经济数据对比
- 政治事件影响

新闻内容：
{news_text}

请以 JSON 格式输出分析结果。""",
        'sentiment_keywords': {
            'bullish': ['ECB鹰派', 'Fed鸽派', '欧元區数据强劲'],
            'bearish': ['ECB鸽派', 'Fed鹰派', '美国数据强劲'],
            'neutral': ['政策一致', '数据中性']
        }
    },
    
    'BTCUSD': {
        'name': '比特币',
        'focus_areas': [
            '监管政策',
            '机构 adoption',
            '链上数据',
            '宏观经济',
            '技术面突破'
        ],
        'key_indicators': [
            'BTC ETF流量',
            '矿工哈希率',
            '交易所储备',
            '恐惧贪婪指数'
        ],
        'prompt_template': """你是一位加密货币市场专家。请分析以下新闻对 BTCUSD（比特币）的影响。

重点关注：
- 监管动态
- 机构资金流向
- 链上指标变化
- 市场情绪

新闻内容：
{news_text}

请以 JSON 格式输出分析结果，特别关注加密市场特有因素。""",
        'sentiment_keywords': {
            'bullish': ['ETF流入', '监管友好', '减半', '机构买入'],
            'bearish': ['监管打压', '交易所黑客', '巨鲸抛售'],
            'neutral': ['横盘', '观望']
        }
    }
}


class SymbolTemplateManager:
    """
    品种模板管理器
    
    根据交易品种自动选择合适的分析模板
    """
    
    def __init__(self):
        self.templates = SYMBOL_TEMPLATES
        self.default_template = self._create_default_template()
    
    def get_template(self, symbol: str) -> Dict:
        """
        获取品种专属模板
        
        Args:
            symbol: 交易品种代码
            
        Returns:
            模板配置字典
        """
        # 标准化符号（大写）
        symbol_upper = symbol.upper()
        
        # 尝试精确匹配
        if symbol_upper in self.templates:
            return self.templates[symbol_upper]
        
        # 尝试部分匹配（例如 XAUUSD -> XAU）
        for key, template in self.templates.items():
            if key.startswith(symbol_upper[:3]):
                return template
        
        # 返回默认模板
        return self.default_template
    
    def customize_prompt(self, 
                        symbol: str, 
                        news_text: str,
                        base_prompt: Optional[str] = None) -> str:
        """
        生成定制化 Prompt
        
        Args:
            symbol: 交易品种
            news_text: 新闻文本
            base_prompt: 基础 Prompt（可选）
            
        Returns:
            定制化后的 Prompt
        """
        template = self.get_template(symbol)
        
        # 如果有自定义基础 prompt，使用它
        if base_prompt:
            return base_prompt.format(news_text=news_text)
        
        # 使用模板中的 prompt
        if 'prompt_template' in template:
            return template['prompt_template'].format(news_text=news_text)
        
        #  fallback：通用 prompt
        return f"""请分析以下新闻对 {symbol} 的影响。

新闻内容：
{news_text}

请以 JSON 格式输出分析结果。"""
    
    def get_focus_areas(self, symbol: str) -> list:
        """获取品种的关注重点领域"""
        template = self.get_template(symbol)
        return template.get('focus_areas', [])
    
    def get_key_indicators(self, symbol: str) -> list:
        """获取品种的关键指标"""
        template = self.get_template(symbol)
        return template.get('key_indicators', [])
    
    def _create_default_template(self) -> Dict:
        """创建默认模板"""
        return {
            'name': '通用',
            'focus_areas': ['基本面', '技术面', '市场情绪'],
            'key_indicators': [],
            'prompt_template': """请分析以下新闻对市场的影响。

新闻内容：
{news_text}

请以 JSON 格式输出分析结果。""",
            'sentiment_keywords': {
                'bullish': ['上涨', '利好', '积极'],
                'bearish': ['下跌', '利空', '消极'],
                'neutral': ['持平', '中性']
            }
        }
    
    def add_custom_template(self, symbol: str, template: Dict):
        """
        添加自定义模板
        
        Args:
            symbol: 交易品种代码
            template: 模板配置
        """
        self.templates[symbol.upper()] = template
    
    def list_available_templates(self) -> list:
        """列出所有可用的模板"""
        return list(self.templates.keys())


# 全局实例
_global_template_manager = None


def get_template_manager() -> SymbolTemplateManager:
    """获取全局模板管理器实例"""
    global _global_template_manager
    if _global_template_manager is None:
        _global_template_manager = SymbolTemplateManager()
    return _global_template_manager
