"""
生成模拟宏观因子数据

目的:
- 演示宏观因子集成流程
- 测试数据对齐逻辑
- 验证模型能够处理扩维输入

核心因子（基于真实统计特性）:
1. TIPS 收益率: 均值 ~1.5%, 标准差 ~0.8%
2. DXY: 均值 ~100, 标准差 ~5
3. VIX: 均值 ~20, 标准差 ~8
4. 10年期美债: 均值 ~4.0%, 标准差 ~0.5%
5. GLD 持仓量: 趋势性数据
6. 美联储资产负债表: 阶梯式增长
"""
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def generate_simulated_macro_data(start_date: str = '2025-11-01', 
                                   end_date: str = '2026-04-14') -> pd.DataFrame:
    """
    生成模拟宏观因子数据
    
    Args:
        start_date: 开始日期
        end_date: 结束日期
    
    Returns:
        DataFrame with simulated macro factors (daily frequency)
    """
    logger.info(f"🎲 Generating simulated macro data from {start_date} to {end_date}...")
    
    # 创建日期索引（日度）
    dates = pd.date_range(start=start_date, end=end_date, freq='D')
    n_days = len(dates)
    
    logger.info(f"   Total days: {n_days}")
    
    # 设置随机种子（可复现）
    np.random.seed(42)
    
    # ==================== 1. TIPS 收益率 (10年期实际利率) ====================
    # 特征: 均值回归 + 趋势 + 噪声
    tips_base = 1.5  # 基础值 (%)
    tips_trend = np.linspace(0, -0.5, n_days)  # 缓慢下降趋势
    tips_mean_reversion = 0.3 * np.sin(2 * np.pi * np.arange(n_days) / 90)  # 季度周期
    tips_noise = np.random.normal(0, 0.15, n_days)  # 日度波动
    
    tips_yield = tips_base + tips_trend + tips_mean_reversion + tips_noise
    tips_yield = np.clip(tips_yield, -1.0, 3.0)  # 合理范围
    
    # ==================== 2. 美元指数 (DXY) ====================
    # 特征: 与 TIPS 负相关 + 自身趋势
    dxy_base = 102.0
    dxy_correlation_with_tips = -8.0 * (tips_yield - tips_base)  # 负相关
    dxy_trend = np.linspace(0, 2.0, n_days)  # 缓慢上升
    dxy_noise = np.random.normal(0, 0.8, n_days)
    
    dxy_close = dxy_base + dxy_correlation_with_tips + dxy_trend + dxy_noise
    dxy_close = np.clip(dxy_close, 90.0, 115.0)
    
    # ==================== 3. VIX 恐慌指数 ====================
    # 特征: 尖峰厚尾分布 + 聚类效应
    vix_base = 18.0
    vix_volatility_clusters = np.abs(np.random.normal(0, 1, n_days)) ** 1.5  # 波动聚集
    vix_shocks = np.zeros(n_days)
    
    # 模拟几次市场冲击（VIX 飙升）
    shock_dates = np.random.choice(range(30, n_days-30), size=5, replace=False)
    for shock_date in shock_dates:
        vix_shocks[shock_date:shock_date+10] += np.exp(-np.arange(10) / 3) * 15
    
    vix_noise = np.random.normal(0, 2, n_days)
    vix_close = vix_base + vix_volatility_clusters * 3 + vix_shocks + vix_noise
    vix_close = np.clip(vix_close, 10.0, 80.0)
    
    # ==================== 4. 10年期美债收益率 ====================
    # 特征: TIPS + 通胀预期
    treasury_base = 4.0
    breakeven_inflation = 2.3 + 0.2 * np.sin(2 * np.pi * np.arange(n_days) / 180)  # 半年周期
    treasury_noise = np.random.normal(0, 0.08, n_days)
    
    treasury_yield = tips_yield + breakeven_inflation + treasury_noise
    treasury_yield = np.clip(treasury_yield, 2.5, 6.0)
    
    # ==================== 5. GLD 持仓量 (吨) ====================
    # 特征: 趋势性 + 季节性
    gld_base = 850.0  # 吨
    gld_trend = np.linspace(0, 50, n_days)  # 持续增长
    gld_seasonal = 20 * np.sin(2 * np.pi * np.arange(n_days) / 365)  # 年度季节
    gld_noise = np.random.normal(0, 5, n_days)
    
    gld_volume = gld_base + gld_trend + gld_seasonal + gld_noise
    gld_volume = np.clip(gld_volume, 800.0, 950.0)
    
    # ==================== 6. 美联储资产负债表 (十亿美元) ====================
    # 特征: 阶梯式变化（FOMC 会议后调整）
    fed_bs_base = 7500.0
    fed_bs_trend = np.linspace(0, 200, n_days)  # 缓慢扩张
    
    # 模拟 FOMC 会议（每 6 周一次）
    fomc_dates = range(0, n_days, 42)
    fed_bs_steps = np.zeros(n_days)
    for fomc_date in fomc_dates:
        change = np.random.choice([-50, 0, 50], p=[0.3, 0.4, 0.3])
        fed_bs_steps[fomc_date:] += change
    
    fed_bs_noise = np.random.normal(0, 10, n_days)
    fed_balance_sheet = fed_bs_base + fed_bs_trend + fed_bs_steps + fed_bs_noise
    
    # ==================== 构建 DataFrame ====================
    macro_df = pd.DataFrame({
        'TIPS_10y': tips_yield,
        'DXY_close': dxy_close,
        'VIX_close': vix_close,
        'Treasury_10y': treasury_yield,
        'GLD_volume': gld_volume,
        'Fed_Balance_Sheet': fed_balance_sheet,
    }, index=dates)
    
    # 添加衍生因子
    macro_df['Breakeven_Inflation'] = macro_df['Treasury_10y'] - macro_df['TIPS_10y']
    macro_df['TIPS_Change_1d'] = macro_df['TIPS_10y'].diff(1)
    macro_df['TIPS_Change_5d'] = macro_df['TIPS_10y'].diff(5)
    macro_df['DXY_Change_1d'] = macro_df['DXY_close'].pct_change(1)
    macro_df['DXY_Change_5d'] = macro_df['DXY_close'].pct_change(5)
    macro_df['VIX_TLT_Ratio'] = macro_df['VIX_close'] / 100  # 简化代理
    
    # 删除 NaN（前几行）
    macro_df = macro_df.dropna()
    
    logger.info(f"✅ Simulated macro data generated:")
    logger.info(f"   Rows: {len(macro_df)}")
    logger.info(f"   Columns: {list(macro_df.columns)}")
    logger.info(f"   Date range: {macro_df.index[0]} to {macro_df.index[-1]}")
    
    # 打印统计摘要
    logger.info(f"\n📊 Statistical Summary:")
    for col in macro_df.columns:
        logger.info(f"   {col:25s}: mean={macro_df[col].mean():8.3f}, "
                   f"std={macro_df[col].std():8.3f}, "
                   f"min={macro_df[col].min():8.3f}, "
                   f"max={macro_df[col].max():8.3f}")
    
    return macro_df


def main():
    """主函数 - 生成并保存模拟数据"""
    
    print("=" * 80)
    print("🎲 Simulated Macro Data Generator")
    print("=" * 80)
    
    # 生成模拟数据
    start_date = '2025-11-01'
    end_date = '2026-04-14'
    
    macro_df = generate_simulated_macro_data(start_date, end_date)
    
    # 加载黄金数据
    print(f"\n📈 Loading gold data...")
    gold_df = pd.read_csv('data/XAUUSD_H1_kalman_filtered.csv')
    gold_df['timestamp'] = pd.to_datetime(gold_df['timestamp'])
    gold_df.set_index('timestamp', inplace=True)
    
    print(f"   Gold data: {len(gold_df)} rows")
    print(f"   Date range: {gold_df.index[0]} to {gold_df.index[-1]}")
    
    # 对齐数据
    print(f"\n🔗 Aligning macro data with gold prices...")
    
    # 重采样宏观数据到小时级别
    macro_resampled = macro_df.resample('h').ffill()
    
    # 合并
    merged_df = pd.concat([gold_df, macro_resampled], axis=1)
    
    # 删除完全为空的行
    merged_df = merged_df.dropna(subset=['close'])
    
    # 前向填充宏观数据的缺失值
    macro_cols = [col for col in merged_df.columns if col not in ['open', 'high', 'low', 'close', 'volume']]
    merged_df[macro_cols] = merged_df[macro_cols].ffill().bfill()
    
    print(f"✅ Merged dataset:")
    print(f"   Rows: {len(merged_df)}")
    print(f"   Columns: {len(merged_df.columns)}")
    print(f"   Macro columns ({len(macro_cols)}): {macro_cols[:5]}...")
    
    # 保存结果
    output_file = 'data/XAUUSD_H1_with_macro_factors_simulated.csv'
    merged_df.to_csv(output_file)
    print(f"\n💾 Saved to: {output_file}")
    
    # 验证数据质量
    print(f"\n🔍 Data Quality Check:")
    print(f"   Missing values per column:")
    missing = merged_df.isnull().sum()
    for col, count in missing.items():
        if count > 0:
            print(f"      {col:30s}: {count} ({count/len(merged_df)*100:.1f}%)")
    
    if missing.sum() == 0:
        print(f"      ✅ No missing values!")
    
    print("\n✅ Simulated macro data generation completed!")
    print("=" * 80)


if __name__ == "__main__":
    main()
