"""
偷步形態檢測（MM 風格多層次漏斗式篩選器）
五重防護架構：
  第一層：趨勢模板（Stage 2 + MA200 上升）
  第二層：VCP 漸進式收縮
  第三層：偷步觸發條件（極度收緊 + RS 上升）
  第四層：分批建倉機制
"""
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from config.vcp_params import CHEAT_PATTERN
import logging

# 導入新模組
from src.scanner.trend_template import is_stage2_uptrend, is_ma200_rising
from src.scanner.vcp_contractions import detect_vcp_contractions, calculate_contraction_quality

logger = logging.getLogger(__name__)


def detect_cheat_entry(df, ticker, rs_rank=50):
    """
    偷步形態檢測（MM 風格多層次漏斗式篩選器）
    
    檢測邏輯：
    1. 趨勢模板：Stage 2 + MA200 上升
    2. VCP 收縮：至少 2 次漸進式收縮
    3. 偷步觸發：
       - 10 日波幅 ≤ 5%
       - 成交量 < 50 日均量 60%
       - 貼近 20 日均線 ≤ 2%
       - RS 線持續上升
    
    Returns
    -------
    dict or None
        包含 cheat_date, status, vcp_quality 等資訊
    """
    if df is None or len(df) < 252:
        return None
    
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)
    
    close = df['Close']
    high = df['High']
    low = df['Low']
    volume = df['Volume']
    
    # ===== 第一層：趨勢模板 =====
    if not is_stage2_uptrend(df):
        return None
    
    if not is_ma200_rising(df):
        return None
    
    # ===== 第二層：VCP 漸進式收縮 =====
    vcp = detect_vcp_contractions(df, lookback_months=6, min_contractions=2)
    if not vcp['has_contraction']:
        return None
    
    vcp_quality = calculate_contraction_quality(df)
    
    # ===== 第三層：偷步觸發條件 =====
    current_price = float(close.iloc[-1])
    
    # 條件 1: 10 日波幅 ≤ 5%
    recent_10d = close.iloc[-10:]
    range_10d = (recent_10d.max() - recent_10d.min()) / recent_10d.min()
    if range_10d > 0.05:  # 5%
        return None
    
    # 條件 2: 成交量 < 50 日均量 60%
    vol_ma50 = volume.rolling(50).mean()
    if len(vol_ma50) < 50:
        return None
    
    current_vol = float(volume.iloc[-1])
    avg_vol = float(vol_ma50.iloc[-1])
    vol_ratio = current_vol / avg_vol if avg_vol > 0 else 1
    
    if vol_ratio >= 0.60:  # < 60%
        return None
    
    # 條件 3: 貼近 20 日均線 ≤ 2%
    ma20 = close.rolling(20).mean()
    if len(ma20) < 20:
        return None
    
    current_ma20 = float(ma20.iloc[-1])
    ma20_dist = abs(current_price - current_ma20) / current_ma20
    
    if ma20_dist > 0.02:  # 2%
        return None
    
    # 條件 4: RS 線持續上升（今日 RS > 10 日前 RS）
    if rs_rank < CHEAT_PATTERN['min_rs_rank']:
        return None
    
    # 計算 RS 趨勢（簡化版：用價格動量代替）
    if len(close) < 10:
        return None
    
    momentum_today = (close.iloc[-1] / close.iloc[-10]) - 1
    momentum_10d_ago = (close.iloc[-10] / close.iloc[-20]) - 1 if len(close) >= 20 else 0
    
    if momentum_today <= momentum_10d_ago:
        return None
    
    # ===== 計算 Pivot 和距離 =====
    pivot = float(high.rolling(50).max().iloc[-1])
    dist_to_pivot = (pivot - current_price) / current_price
    
    # 判斷偷步類型
    cheat_type = 'low_cheat' if dist_to_pivot > 0.03 else 'mid_cheat'
    
    # 獲取日期
    cheat_date = df.index[-1].strftime('%Y-%m-%d') if hasattr(df.index[-1], 'strftime') else str(df.index[-1])[:10]
    
    result = {
        'days_ago': 0,
        'cheat_date': cheat_date,
        'cheat_price': round(current_price, 2),
        'cheat_type': cheat_type,
        'pivot': round(pivot, 2),
        'distance_to_pivot_today': round(dist_to_pivot * 100, 2),
        'rs_rank': rs_rank,
        'tight_range': round(range_10d * 100, 2),
        'volume_ratio': round(vol_ratio, 2),
        'ma20_distance': round(ma20_dist * 100, 2),
        'vcp_contraction_count': vcp['contraction_count'],
        'vcp_is_progressive': vcp['is_progressive'],
        'vcp_quality_score': vcp_quality,
        'status': 'active',
        'stage': 'cheat_entry',
        'ticker': ticker,
        'current_price': round(current_price, 2),
    }
    
    logger.info(f"  {ticker} CHEAT_ENTRY ({cheat_type}) — {cheat_date} VCP_Q={vcp_quality}")
    
    return result
