"""
风险管理 Agent
负责实时监控账户风险，具有一票否决权

职责:
- 监控日盈利目标
- 监控日最大回撤
- 检查交易权限
- 评估市场风险（波动率、流动性）
- 一票否决权
"""

from typing import Dict, Optional
from datetime import datetime
import logging
import sys
from pathlib import Path

try:
    from loguru import logger
except ImportError:
    logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
    logger = logging.getLogger(__name__)

import sys
sys.path.append(str(Path(__file__).parent.parent))

from core.risk_controller import DailyRiskController, RiskLevel

from .base_agent import BaseAgent
from .signal_types import TradingSignal, SignalType, create_signal


class RiskAgent(BaseAgent):
    """
    风险管理智能体
    
    特点:
    - 具有最高优先级
    - 可以一票否决其他 Agent 的决策
    - 实时监控账户状态
    """
    
    def __init__(self, config: Optional[Dict] = None, risk_controller: Optional[DailyRiskController] = None):
        super().__init__("RiskAgent", config)
        
        # 风控控制器（核心）
        self.risk_controller = risk_controller
        
        # 配置参数
        self.check_volatility = self.config.get('check_volatility', True)
        self.check_liquidity = self.config.get('check_liquidity', True)
        self.volatility_threshold = self.config.get('volatility_threshold', 2.0)  # ATR 倍数
        
        # 仓位计算参数
        self.risk_per_trade = self.config.get('risk_per_trade', 0.02)  # 每笔交易风险 2%
        self.default_stop_loss_pips = self.config.get('default_stop_loss_pips', 50)  # 默认止损 50 点
        self.min_position = self.config.get('min_position', 0.01)  # 最小仓位
        
        # ✅ 修复: 从 position_management 读取 max_position
        position_mgmt = self.config.get('position_management', {})
        self.max_position = position_mgmt.get('max_position', self.config.get('max_position', 1.0))
        
        # 动态止损止盈配置
        dynamic_sl_config = self.config.get('dynamic_stop_loss', {})
        self.dynamic_sl_enabled = dynamic_sl_config.get('enabled', True)
        self.atr_multiplier_sl = dynamic_sl_config.get('atr_multiplier_sl', 2.0)
        self.atr_multiplier_tp = dynamic_sl_config.get('atr_multiplier_tp', 4.0)
        self.min_stop_loss_points = dynamic_sl_config.get('min_stop_loss_points', 500)
        self.max_stop_loss_points = dynamic_sl_config.get('max_stop_loss_points', 2000)
        self.risk_reward_ratio = dynamic_sl_config.get('risk_reward_ratio', 2.0)
        
        logger.info(f"🛡️ RiskAgent 动态止损配置: enabled={self.dynamic_sl_enabled}, "
                   f"min_sl={self.min_stop_loss_points}点, max_sl={self.max_stop_loss_points}点, "
                   f"rr_ratio={self.risk_reward_ratio}")
        
        # 移动止损配置
        trailing_config = self.config.get('trailing_stop', {})
        self.trailing_stop_enabled = trailing_config.get('enabled', True)
        self.trailing_activation_points = trailing_config.get('activation_points', 300)
        self.trailing_distance_points = trailing_config.get('trailing_distance_points', 200)
        self.trailing_step_size = trailing_config.get('step_size_points', 50)
        
        # 市场风险状态
        self.market_risk_state = {
            'volatility': 'NORMAL',
            'liquidity': 'GOOD',
            'spread': 'TIGHT'
        }
        
        # 账户信息缓存
        self.account_info = None
        
        # MT5连接器（可由外部注入）
        self.mt5_connector = None
        
        logger.info("🛡️ RiskAgent 初始化完成" + 
                   (" - 已连接风控系统" if risk_controller else ""))
    
    def set_mt5_connector(self, connector) -> None:
        """设置MT5连接器"""
        self.mt5_connector = connector
        logger.info("🔗 RiskAgent 已连接MT5")

    def analyze(self, market_data: Optional[Dict] = None) -> Optional[TradingSignal]:
        """
        分析当前风险状态
        
        Args:
            market_data: 可选的市场数据（用于评估市场风险）
        
        Returns:
            TradingSignal: ALLOWED（允许交易）或 VETO（禁止交易）
        """
        try:
            # 如果 market_data 中包含 account_info，更新缓存
            print(f"\n{'='*60}")
            print(f"DEBUG: RiskAgent.analyze 被调用")
            print(f"DEBUG: market_data type = {type(market_data)}")
            if market_data:
                print(f"DEBUG: market_data keys = {market_data.keys()}")
                if 'account_info' in market_data:
                    print(f"DEBUG: ✅ market_data 包含 account_info")
                    print(f"DEBUG: account_info = {market_data['account_info']}")
                else:
                    print(f"DEBUG: ⚠️ market_data 不包含 account_info")
            print(f"{'='*60}\n")
            
            if market_data and 'account_info' in market_data:
                self.account_info = market_data['account_info']
                print(f"✅ RiskAgent 收到账户信息: balance={self.account_info.get('balance')}, equity={self.account_info.get('equity')}")
                logger.info(f"✅ RiskAgent 收到账户信息: balance={self.account_info.get('balance')}, equity={self.account_info.get('equity')}")
            else:
                print(f"⚠️ RiskAgent 未收到 account_info")
                logger.warning("⚠️ RiskAgent 未收到 account_info")
                logger.debug(f"market_data keys: {market_data.keys() if market_data else 'None'}")
            
            # 1. 检查账户风险（必须）
            account_risk_status = self._check_account_risk()
            
            if not account_risk_status['allowed']:
                # 🎯 V2.1: 动态置信度 - 根据风险等级调整
                risk_level = account_risk_status.get('risk_level', 'UNKNOWN')
                confidence = self._calculate_risk_confidence(risk_level, account_risk_status)
                
                # 账户风险触发，直接否决
                signal = create_signal(
                    agent_name=self.name,
                    signal='hold',
                    confidence=confidence,
                    reasoning=f"账户风险：{account_risk_status['reason']} (置信度:{confidence:.2f})",
                    metadata={
                        'veto': True,
                        'risk_level': account_risk_status.get('risk_level'),
                        'account_status': account_risk_status
                    }
                )
                
                logger.warning(f"🚫 RiskAgent 否决交易：{account_risk_status['reason']} (conf={confidence:.2f})")
                self.last_signal = signal
                self.last_analysis_time = datetime.now()
                return signal
            
            # 2. 检查市场风险（可选）
            market_risk_status = {}
            if self.check_volatility and market_data:
                market_risk_status['volatility'] = self._check_volatility(market_data)
            
            if self.check_liquidity and market_data:
                market_risk_status['liquidity'] = self._check_liquidity(market_data)
            
            # 3. 综合评估
            veto_reasons = []
            
            for risk_type, status in market_risk_status.items():
                if not status['allowed']:
                    veto_reasons.append(f"{risk_type}: {status['reason']}")
            
            if veto_reasons:
                # 🎯 V2.1: 动态置信度 - 市场风险
                confidence = 0.85  # 市场风险默认0.85，可根据具体风险类型调整
                
                # 市场风险触发
                reason_str = "; ".join(veto_reasons)
                signal = create_signal(
                    agent_name=self.name,
                    signal='hold',
                    confidence=confidence,
                    reasoning=f"市场风险：{reason_str} (置信度:{confidence:.2f})",
                    metadata={
                        'veto': True,
                        'market_risk': market_risk_status
                    }
                )
                
                logger.warning(f"🚫 RiskAgent 警告市场风险：{reason_str} (conf={confidence:.2f})")
            else:
                # 一切正常，允许交易
                suggested_position = self._calculate_suggested_position()
                
                signal = create_signal(
                    agent_name=self.name,
                    signal='allowed',  # 使用ALLOWED信号，不参与方向投票
                    confidence=1.0,
                    reasoning="风险水平正常，允许交易",
                    metadata={
                        'veto': False,
                        'account_status': account_risk_status,
                        'market_risk': market_risk_status,
                        'suggested_position': suggested_position
                    },
                    suggested_position=suggested_position
                )
                
                logger.debug("✅ RiskAgent: 风险检查通过")
            
            # 更新状态
            self.last_signal = signal
            self.last_analysis_time = datetime.now()
            
            # 发布到消息总线
            from .message_bus import publish, Topics
            publish(Topics.RISK_SIGNAL, signal.to_dict(), sender=self.name)
            
            return signal
            
        except Exception as e:
            logger.error(f"RiskAgent 分析失败：{e}", exc_info=True)
            # 故障时返回保守信号
            return create_signal(
                agent_name=self.name,
                signal='hold',
                confidence=0.5,
                reasoning=f"异常：{str(e)}"
            )
    
    def _check_account_risk(self) -> Dict:
        """
        检查账户风险
        
        Returns:
            Dict: {
                'allowed': bool,
                'reason': str,
                'risk_level': str (optional)
            }
        """
        if not self.risk_controller:
            logger.error("🚫 未配置风控控制器，为避免无风控裸奔，禁止交易")
            return {'allowed': False, 'reason': 'No controller: 风控不可用，禁止交易'}
        
        try:
            # 获取最新净值（需要从 MT5 获取，这里简化处理）
            current_equity = self._get_current_equity()
            
            if current_equity is None:
                # 无法获取净值，为安全起见禁止交易
                logger.error("🚫 无法获取账户净值，风控检查降级，禁止交易！")
                return {'allowed': False, 'reason': '无法获取账户净值，为安全起见禁止交易'}
            
            # 更新风控状态
            risk_status = self.risk_controller.update_equity(current_equity)
            
            # 检查是否允许交易
            allowed, reason = self.risk_controller.check_trading_permission(current_equity)
            
            result = {
                'allowed': allowed,
                'reason': reason,
                'risk_level': self.risk_controller.risk_level.value
            }
            
            if not allowed:
                logger.warning(f"🚫 风控禁止交易：{reason}")
            
            return result
            
        except Exception as e:
            logger.error(f"账户风险检查失败，为安全起见禁止交易：{e}")
            return {'allowed': False, 'reason': f'Error: {str(e)}'}
    
    def _check_volatility(self, market_data: Dict) -> Dict:
        """
        检查波动率风险
        
        Args:
            market_data: 包含 ATR 等指标
        
        Returns:
            Dict: {'allowed': bool, 'reason': str}
        """
        try:
            import math

            data_5m = market_data.get('5M', {})
            
            if data_5m is None or 'atr' not in data_5m:
                return {'allowed': True, 'reason': 'No ATR data'}
            
            # 5M 数据通常是 pandas DataFrame，atr 为 Series（索引非整数）
            # 统一转成 float 列表后按下标取值，避免 Series[-1] 抛 KeyError
            raw_atr = data_5m['atr']
            if hasattr(raw_atr, 'dropna'):
                raw_atr = raw_atr.dropna()
            
            atr_values = []
            for value in raw_atr:
                try:
                    num = float(value)
                except (TypeError, ValueError):
                    continue
                if math.isnan(num) or math.isinf(num):
                    continue
                atr_values.append(num)
            
            if not atr_values:
                return {'allowed': True, 'reason': 'No ATR data'}
            
            current_atr = atr_values[-1]
            
            if len(atr_values) > 20:
                history = atr_values[-20:-1]
                avg_atr = sum(history) / len(history) if history else current_atr
            else:
                avg_atr = current_atr
            
            # 当前 ATR 是平均值的倍数
            atr_ratio = current_atr / avg_atr if avg_atr > 0 else 1.0
            
            self.market_risk_state['volatility'] = 'HIGH' if atr_ratio > self.volatility_threshold else 'NORMAL'
            
            if atr_ratio > self.volatility_threshold:
                return {
                    'allowed': False,
                    'reason': f'波动率过高：ATR ratio={atr_ratio:.2f}x'
                }
            
            return {'allowed': True, 'reason': 'Volatility normal'}
            
        except Exception as e:
            logger.error(f"波动率检查失败，为安全起见禁止交易：{e}")
            return {'allowed': False, 'reason': f'Error: {str(e)}'}
    
    def _check_liquidity(self, market_data: Dict) -> Dict:
        """
        检查流动性风险
        
        Args:
            market_data: 包含点差、成交量数据
        
        Returns:
            Dict: {'allowed': bool, 'reason': str}
        """
        try:
            # 简化实现：检查点差
            if 'spread' in market_data:
                spread = market_data['spread']
                
                # 点差过大（如超过 0.5%）
                if spread > 0.005:
                    self.market_risk_state['spread'] = 'WIDE'
                    return {
                        'allowed': False,
                        'reason': f'点差过大：{spread*10000:.1f} pips'
                    }
            
            return {'allowed': True, 'reason': 'Liquidity good'}
            
        except Exception as e:
            logger.error(f"流动性检查失败，为安全起见禁止交易：{e}")
            return {'allowed': False, 'reason': f'Error: {str(e)}'}
    
    def _calculate_risk_confidence(self, risk_level: str, risk_status: Dict) -> float:
        """
        🎯 V2.1: 基于风险等级动态计算置信度
        
        Args:
            risk_level: 风险等级 (CRITICAL/HIGH/MEDIUM/LOW/NORMAL)
            risk_status: 风险状态详情
        
        Returns:
            float: 置信度 (0.5-1.0)
        """
        # 根据风险等级设置基础置信度
        base_confidence_map = {
            'CRITICAL': 1.0,   # 极度危险，完全确定要否决
            'HIGH': 0.90,      # 高风险，高度确定
            'MEDIUM': 0.75,    # 中等风险
            'LOW': 0.60,       # 低风险
            'NORMAL': 0.50     # 正常状态
        }
        
        base_confidence = base_confidence_map.get(risk_level, 0.7)
        
        # 🎯 V2.1: 根据距离阈值的远近微调置信度
        # 例如：回撤越接近阈值，置信度越高
        if 'drawdown_pct' in risk_status and 'max_drawdown' in risk_status:
            drawdown = risk_status['drawdown_pct']
            threshold = risk_status['max_drawdown']
            
            if threshold > 0:
                # 距离阈值的比例 (0=刚触发, 1=远未到达)
                distance_ratio = max(0, 1.0 - drawdown / threshold)
                
                # 距离越近，置信度越高（最多±0.1调整）
                adjustment = 0.1 * (1.0 - distance_ratio)
                final_confidence = base_confidence + adjustment
            else:
                final_confidence = base_confidence
        else:
            final_confidence = base_confidence
        
        # 限制范围
        final_confidence = max(0.5, min(1.0, final_confidence))
        
        logger.debug(f"   🔢 RiskAgent置信度: level={risk_level}, base={base_confidence:.2f}, final={final_confidence:.2f}")
        
        return final_confidence
    
    def _calculate_suggested_position(self) -> float:
        """
        计算建议仓位
        
        Returns:
            float: 建议手数
        """
        try:
            logger.info(f"🔍 RiskAgent._calculate_suggested_position 被调用")
            logger.info(f"   self.account_info = {self.account_info}")
            
            # 获取账户净值
            equity = None
            if self.account_info:
                equity = self.account_info.get('equity') or self.account_info.get('balance')
                logger.info(f"   从 account_info 获取 equity: ${equity}")
            
            # 如果无法获取账户信息，尝试从风控控制器获取
            if not equity and self.risk_controller:
                # 这里假设 risk_controller 有获取账户信息的方法
                logger.warning("   尝试从 risk_controller 获取（未实现）")
                pass
            
            # 如果仍然没有，使用缓存余额作为默认值
            if not equity:
                fallback_balance = self.account_info.get('balance', 100000) if self.account_info else 100000
                equity = fallback_balance
                logger.warning(f"⚠️ RiskAgent: 无法获取净值，使用余额作为默认值 ${equity}")
            
            # 基于风险百分比计算仓位
            # 公式：position_size = (equity * risk_percent) / (stop_loss_pips * pip_value)
            # 简化：假设每手 XAUUSD 每点价值 $1，止损 50 点 = $50/手
            
            risk_amount = equity * self.risk_per_trade  # 可承受的风险金额
            stop_loss_pips = self.default_stop_loss_pips
            pip_value_per_lot = 1.0  # XAUUSD 每手每点价值（简化）
            
            # 计算理论仓位
            theoretical_position = risk_amount / (stop_loss_pips * pip_value_per_lot)
            
            logger.info(f"   计算过程: equity=${equity}, risk={self.risk_per_trade:.0%}, risk_amount=${risk_amount:.2f}")
            logger.info(f"   理论仓位: {theoretical_position:.2f}手")
            
            # 限制在合理范围内
            position_size = max(self.min_position, min(theoretical_position, self.max_position))
            
            # 调整为标准手数（0.01 的倍数）
            position_size = round(position_size * 100) / 100
            
            logger.info(
                f"✅ RiskAgent 计算仓位: {position_size:.2f}手 "
                f"(equity=${equity:.2f}, risk={self.risk_per_trade:.0%}, "
                f"risk_amount=${risk_amount:.2f}, stop_loss={stop_loss_pips}pips)"
            )
            
            return position_size
            
        except Exception as e:
            logger.error(f"❌ RiskAgent 计算仓位失败: {e}", exc_info=True)
            return self.min_position
    
    def _get_current_equity(self) -> Optional[float]:
        """获取当前账户净值"""
        # 1. 优先从 MT5Connector 获取
        mt5_connector = getattr(self, 'mt5_connector', None)
        if mt5_connector is not None:
            try:
                account_info = mt5_connector.get_account_info()
                if account_info and 'equity' in account_info:
                    equity = account_info['equity']
                    if equity is not None:
                        return equity
            except Exception as e:
                logger.warning(f"从MT5获取净值失败: {e}")
        
        # 2. 其次从缓存获取
        if hasattr(self, 'account_info') and self.account_info and 'equity' in self.account_info:
            return self.account_info['equity']
        
        # 3. 都不行
        logger.error("❌ 无法获取账户净值，风控检查降级！")
        return None
    
    def has_veto_power(self) -> bool:
        """
        检查是否使用了一票否决权
        
        Returns:
            bool
        """
        if self.last_signal and 'veto' in self.last_signal.metadata:
            return self.last_signal.metadata['veto']
        return False
    
    def calculate_dynamic_stop_loss(
        self,
        current_price: float,
        direction: str,
        atr_value: Optional[float] = None,
        point: float = 0.01,
        account_balance: Optional[float] = None,
        consecutive_losses: int = 0
    ) -> Dict[str, float]:
        """
        计算动态止损止盈价格（增强版）
        
        Args:
            current_price: 当前价格
            direction: 方向 ('BUY' or 'SELL')
            atr_value: ATR 值（如果为 None，使用默认点数）
            point: 点值
            account_balance: 账户余额（用于仓位计算）
            consecutive_losses: 连续亏损次数（用于风险控制）
            
        Returns:
            Dict: {'sl': 止损价格, 'tp': 止盈价格, 'sl_points': 止损点数, 'tp_points': 止盈点数,
                   'position_size': 建议仓位, 'risk_amount': 风险金额}
        """
        try:
            # ===== 1. 根据连续亏损调整风险比例 =====
            adjusted_risk_per_trade = self.risk_per_trade
            
            if consecutive_losses >= 3:
                # 连续亏损3次以上，降低风险到50%
                adjusted_risk_per_trade *= 0.5
                logger.warning(f"⚠️ 连续亏损{consecutive_losses}次，风险降至 {adjusted_risk_per_trade*100:.1f}%")
            elif consecutive_losses >= 2:
                # 连续亏损2次，降低风险到70%
                adjusted_risk_per_trade *= 0.7
                logger.info(f"📉 连续亏损{consecutive_losses}次，风险降至 {adjusted_risk_per_trade*100:.1f}%")
            
            # ===== 2. 计算动态止损点数 =====
            if self.dynamic_sl_enabled and atr_value:
                # 将 ATR 转换为点数
                atr_points = atr_value / point
                
                # 🎯 优化：基于波动率调整 ATR 倍数（更紧凑的止损）
                if atr_points < 200:
                    # 低波动: 使用较小倍数 (1.2x)
                    atr_multiplier = 1.2
                    volatility_state = "LOW"
                elif atr_points < 400:
                    # 中等波动: 标准倍数 (1.5x)
                    atr_multiplier = self.atr_multiplier_sl
                    volatility_state = "NORMAL"
                else:
                    # 高波动: 使用较大倍数 (1.8x)
                    atr_multiplier = 1.8
                    volatility_state = "HIGH"
                
                # 计算止损点数
                sl_points = atr_points * atr_multiplier
                
                # 限制在优化后的合理范围内（500-1000点）
                sl_points = max(self.min_stop_loss_points, min(sl_points, self.max_stop_loss_points))
                
                # 根据风险收益比计算止盈点数
                tp_points = sl_points * self.risk_reward_ratio
                
                logger.info(f"📊 动态止损计算: ATR={atr_value:.2f} ({atr_points:.0f}点), "
                           f"波动率={volatility_state}, 倍数={atr_multiplier}x, "
                           f"SL={sl_points:.0f}点, TP={tp_points:.0f}点")
            else:
                # 使用固定点数（优先使用 min_stop_loss_points）
                sl_points = self.min_stop_loss_points if self.dynamic_sl_enabled else self.default_stop_loss_pips
                tp_points = sl_points * self.risk_reward_ratio
                
                logger.info(f"📊 固定止损计算: SL={sl_points}点, TP={tp_points}点")
            
            # 计算实际价格
            if direction == 'BUY':
                sl_price = current_price - sl_points * point
                tp_price = current_price + tp_points * point
            else:  # SELL
                sl_price = current_price + sl_points * point
                tp_price = current_price - tp_points * point
            
            # ===== 3. 计算建议仓位 =====
            position_size = None
            risk_amount = None
            
            if account_balance:
                # 风险金额 = 账户余额 × 调整后的风险比例
                risk_amount = account_balance * adjusted_risk_per_trade
                
                # 每手亏损金额（黄金: 1手 = 100盎司）
                contract_size = 100  # XAUUSD 合约大小
                loss_per_lot = sl_points * point * contract_size
                
                # 计算手数
                position_size = risk_amount / loss_per_lot
                
                # 限制在合理范围内
                position_size = max(self.min_position, min(position_size, self.max_position))
                
                # 四舍五入到2位小数
                position_size = round(position_size, 2)
                
                logger.info(f"💰 仓位计算: 账户=${account_balance:.2f}, 风险={adjusted_risk_per_trade*100:.1f}%, "
                           f"风险金额=${risk_amount:.2f}, 止损{sl_points}点, 建议仓位={position_size}手")
            
            return {
                'sl': round(sl_price, 2),
                'tp': round(tp_price, 2),
                'sl_points': int(sl_points),
                'tp_points': int(tp_points),
                'position_size': position_size,
                'risk_amount': risk_amount
            }
            
        except Exception as e:
            logger.error(f"❌ 动态止损计算失败: {e}")
            # 返回默认值
            if direction == 'BUY':
                return {
                    'sl': current_price - self.default_stop_loss_pips * point,
                    'tp': current_price + self.default_stop_loss_pips * self.risk_reward_ratio * point,
                    'sl_points': self.default_stop_loss_pips,
                    'tp_points': int(self.default_stop_loss_pips * self.risk_reward_ratio)
                }
            else:
                return {
                    'sl': current_price + self.default_stop_loss_pips * point,
                    'tp': current_price - self.default_stop_loss_pips * self.risk_reward_ratio * point,
                    'sl_points': self.default_stop_loss_pips,
                    'tp_points': int(self.default_stop_loss_pips * self.risk_reward_ratio)
                }
    
    def check_trailing_stop(
        self,
        current_price: float,
        entry_price: float,
        current_sl: float,
        direction: str,
        point: float = 0.01
    ) -> Optional[float]:
        """
        检查是否需要移动止损
        
        Args:
            current_price: 当前价格
            entry_price: 入场价格
            current_sl: 当前止损价格
            direction: 方向 ('BUY' or 'SELL')
            point: 点值
            
        Returns:
            Optional[float]: 新的止损价格（如果需要移动），否则返回 None
        """
        if not self.trailing_stop_enabled:
            return None
        
        try:
            # 计算盈利点数
            if direction == 'BUY':
                profit_points = (current_price - entry_price) / point
            else:  # SELL
                profit_points = (entry_price - current_price) / point
            
            # 检查是否达到激活条件
            if profit_points < self.trailing_activation_points:
                return None
            
            # 计算新的止损价格
            if direction == 'BUY':
                new_sl = current_price - self.trailing_distance_points * point
                # 只向上移动
                if new_sl > current_sl + self.trailing_step_size * point:
                    logger.info(f"🔄 移动止损 (BUY): {current_sl:.2f} → {new_sl:.2f} "
                               f"(盈利: {profit_points:.0f}点)")
                    return round(new_sl, 2)
            else:  # SELL
                new_sl = current_price + self.trailing_distance_points * point
                # 只向下移动
                if new_sl < current_sl - self.trailing_step_size * point:
                    logger.info(f"🔄 移动止损 (SELL): {current_sl:.2f} → {new_sl:.2f} "
                               f"(盈利: {profit_points:.0f}点)")
                    return round(new_sl, 2)
            
            return None
            
        except Exception as e:
            logger.error(f"❌ 移动止损检查失败: {e}")
            return None
    
    def get_risk_report(self) -> Dict:
        """
        获取详细风控报告
        
        Returns:
            Dict: 风控报告
        """
        report = {
            'account_risk': self._check_account_risk(),
            'market_risk': self.market_risk_state,
            'veto_active': self.has_veto_power(),
            'last_update': self.last_analysis_time.isoformat() if self.last_analysis_time else None
        }
        
        if self.risk_controller:
            report['controller_status'] = self.risk_controller.get_risk_report()
        
        return report
