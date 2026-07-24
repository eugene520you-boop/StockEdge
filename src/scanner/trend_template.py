"""
Mark Minervini 趨勢模板（Trend Template）
五重防護 — 第一層：趨勢確認
"""
import numpy as np
import pandas as pd


def is_ma200_rising(df, lookback=30):
    """
    檢查 200 日均線是否正在上升
    條件：今日 MA200 > 30 日前 MA200
    
    Args:
        df: DataFrame with 'Close' column
        lookback: 比較的天數（預設 30 日）
    
    Returns:
        bool: MA200 是否上升中
    """
    if len(df) < 200 + lookback:
        return False
    
    close = df['Close']
    ma200 = close.rolling(200).mean()
    
    if len(ma200) < lookback + 1:
        return False
    
    current_ma200 = ma200.iloc[-1]
    past_ma200 = ma200.iloc[-lookback - 1]
    
    # 檢查 NaN
    if np.isnan(current_ma200) or np.isnan(past_ma200):
        return False
    
    return current_ma200 > past_ma200


def is_stage2_uptrend(df):
    """
    檢查是否處於第二階段上升趨勢（Minervini Stage 2）
    
    條件：
    1. 股價 > 50 日均線
    2. 50 日均線 > 200 日均線
    3. 200 日均線上升中
    4. 股價 > 52 週低點（約 252 日）
    
    Args:
        df: DataFrame with 'Close' column
    
    Returns:
        bool: 是否處於 Stage 2
    """
    if len(df) < 252:
        return False
    
    close = df['Close']
    ma50 = close.rolling(50).mean()
    ma200 = close.rolling(200).mean()
    
    current_price = close.iloc[-1]
    current_ma50 = ma50.iloc[-1]
    current_ma200 = ma200.iloc[-1]
    
    # 檢查 NaN
    if np.isnan(current_ma50) or np.isnan(current_ma200):
        return False
    
    # 條件 1: 股價 > MA50
    if current_price <= current_ma50:
        return False
    
    # 條件 2: MA50 > MA200
    if current_ma50 <= current_ma200:
        return False
    
    # 條件 3: MA200 上升中
    if not is_ma200_rising(df):
        return False
    
    # 條件 4: 股價 > 52 週低點
    low_52w = close.iloc[-252:].min()
    if current_price <= low_52w:
        return False
    
    return True


def check_trend_template(df):
    """
    完整趨勢模板檢查（Minervini 10 條規則簡化版）
    
    Returns:
        dict: {
            'stage2': bool,
            'ma200_rising': bool,
            'price_above_ma50': bool,
            'ma50_above_ma200': bool,
            'above_52w_low': bool
        }
    """
    result = {
        'stage2': False,
        'ma200_rising': False,
        'price_above_ma50': False,
        'ma50_above_ma200': False,
        'above_52w_low': False
    }
    
    if len(df) < 252:
        return result
    
    close = df['Close']
    ma50 = close.rolling(50).mean()
    ma200 = close.rolling(200).mean()
    
    current_price = close.iloc[-1]
    current_ma50 = ma50.iloc[-1]
    current_ma200 = ma200.iloc[-1]
    
    if np.isnan(current_ma50) or np.isnan(current_ma200):
        return result
    
    result['price_above_ma50'] = current_price > current_ma50
    result['ma50_above_ma200'] = current_ma50 > current_ma200
    result['ma200_rising'] = is_ma200_rising(df)
    result['above_52w_low'] = current_price > close.iloc[-252:].min()
    result['stage2'] = all([
        result['price_above_ma50'],
        result['ma50_above_ma200'],
        result['ma200_rising'],
        result['above_52w_low']
    ])
    
    return result
