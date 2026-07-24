"""
VCP 漸進式收縮檢測（Volatility Contraction Pattern）
五重防護 — 第二層：收縮形態確認
"""
import numpy as np
import pandas as pd
from scipy.signal import argrelextrema


def detect_vcp_contractions(df, lookback_months=6, min_contractions=2):
    """
    檢測 VCP 漸進式收縮形態
    
    邏輯：
    1. 提取最近 6 個月的擺動高點和低點
    2. 檢查每次擺動幅度是否逐次減少
    3. 收縮次數至少 2 次（即 3 個擺動點）
    
    Args:
        df: DataFrame with 'Close', 'High', 'Low' columns
        lookback_months: 回顧月數（預設 6 個月）
        min_contractions: 最少收縮次數（預設 2 次）
    
    Returns:
        dict: {
            'has_contraction': bool,
            'contraction_count': int,
            'contractions': list of tuples (amplitude_pct, is_decreasing),
            'is_progressive': bool  # 是否漸進式收縮
        }
    """
    result = {
        'has_contraction': False,
        'contraction_count': 0,
        'contractions': [],
        'is_progressive': False
    }
    
    lookback_days = lookback_months * 21  # 約 126 個交易日
    if len(df) < lookback_days:
        return result
    
    # 截取最近 N 個月的數據
    recent = df.iloc[-lookback_days:].copy()
    close = recent['Close'].values
    
    # 尋找擺動高點和低點
    # 使用簡單方法：局部極值
    order = 10  # 左右各 10 個點
    highs = argrelextrema(close, np.greater, order=order)[0]
    lows = argrelextrema(close, np.less, order=order)[0]
    
    if len(highs) < 2 or len(lows) < 2:
        return result
    
    # 交替提取高點和低點
    swing_points = []
    h_idx, l_idx = 0, 0
    
    # 從第一個點開始
    if highs[0] < lows[0]:
        swing_points.append(('high', highs[0], close[highs[0]]))
        h_idx = 1
    else:
        swing_points.append(('low', lows[0], close[lows[0]]))
        l_idx = 1
    
    # 交替添加
    while h_idx < len(highs) and l_idx < len(lows):
        if highs[h_idx] < lows[l_idx]:
            if swing_points[-1][0] != 'high':
                swing_points.append(('high', highs[h_idx], close[highs[h_idx]]))
            h_idx += 1
        else:
            if swing_points[-1][0] != 'low':
                swing_points.append(('low', lows[l_idx], close[lows[l_idx]]))
            l_idx += 1
    
    # 需要至少 3 個擺動點（高-低-高 或 低-高-低）
    if len(swing_points) < 3:
        return result
    
    # 計算每次擺動幅度
    contractions = []
    for i in range(len(swing_points) - 1):
        p1_type, p1_idx, p1_val = swing_points[i]
        p2_type, p2_idx, p2_val = swing_points[i + 1]
        
        amplitude = abs(p2_val - p1_val) / p1_val * 100
        contractions.append(amplitude)
    
    result['contraction_count'] = len(contractions)
    result['contractions'] = contractions
    
    # 檢查是否漸進式收縮（每次幅度遞減）
    if len(contractions) >= min_contractions:
        result['has_contraction'] = True
        
        # 檢查是否遞減
        is_decreasing = all(contractions[i] > contractions[i + 1] 
                           for i in range(len(contractions) - 1))
        result['is_progressive'] = is_decreasing
    
    return result


def calculate_contraction_quality(df):
    """
    計算收縮質量評分
    
    評分標準：
    - 收縮次數 ≥ 4 次 → +2 分
    - 收縮次數 ≥ 3 次 → +1 分
    - 漸進式收縮 → +2 分
    - 最後一次收縮 < 5% → +1 分
    
    Returns:
        int: 質量評分（0-5）
    """
    vcp = detect_vcp_contractions(df)
    score = 0
    
    if not vcp['has_contraction']:
        return 0
    
    # 收縮次數評分
    if vcp['contraction_count'] >= 4:
        score += 2
    elif vcp['contraction_count'] >= 3:
        score += 1
    
    # 漸進式收縮評分
    if vcp['is_progressive']:
        score += 2
    
    # 最後一次收縮幅度評分
    if vcp['contractions']:
        last_contraction = vcp['contractions'][-1]
        if last_contraction < 5:
            score += 1
    
    return score
