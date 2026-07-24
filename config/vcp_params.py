# VCP 完整參數配置（已校準）
VCP = {
    # 形態條件
    'contraction_count': 3,
    'handle_days': 5,
    'handle_volatility': 0.12,
    'volume_contraction': 0.80,
    'breakout_volume_ratio': 1.4,
    # 交易規則
    'stop_loss_pct': 0.10,
    'target_pct': 0.25,
    'max_hold_days': 45,
    # 趨勢條件 (Stage 2)
    'stage2_ma_short': 50,
    'stage2_ma_long': 200,
    # 流動性篩選
    'min_price': 5.0,
    'min_avg_volume': 500000,
    # 兩層名單距離配置
    'ready_distance_max': 0.03,
    'ready_distance_min': -0.05,
    'watchlist_distance_max': 0.06,
}

# 報告顯示配置
REPORT = {
    'show_ready_list': True,
    'show_watchlist': False,
    'max_ready_display': 15,
}

# 基本面過濾參數（Minervini SEPA 風格）
FUNDAMENTAL = {
    'min_eps_growth': 0.20,      # 季度 EPS 增長 ≥ 20%
    'min_revenue_growth': 0.20,  # 季度營收增長 ≥ 20%
    'min_roe': 0.15,             # ROE ≥ 15%
    'allow_missing': True,       # 數據缺失時是否仍允許（True = 標記但不過濾）
}

# 第二階段早期過濾（Early Stage 2 Filter）
EARLY_STAGE2 = {
    'enable': True,
    'pct_from_low_min': 0.25,      # 距 52週低點 ≥ 25%
    'pct_from_low_max': 0.40,      # 距 52週低點 ≤ 40%
    'pct_to_high_min': 0.15,       # 距 52週高點 ≥ 15%
    'pct_to_high_max': 0.30,       # 距 52週高點 ≤ 30%
    'min_rs_rank': 80,             # RS ≥ 80（理想 ≥ 90）
}

# VCP 形態參數（正式突破買點）
VCP_PATTERN = {
    'contraction_count': 3,          # 收縮次數 ≥ 3
    'handle_volatility': 0.12,       # 手柄波動 ≤ 12%
    'max_distance_to_pivot': 0.03,   # 距 pivot ≤ 3%
    'breakout_volume_ratio': 1.4,    # 突破量 > 140% 50日均量
    'min_rs_rank': 80,               # RS ≥ 80
    'enable_early_stage2': False,    # VCP 不需要早期過濾
    'max_distance_to_52w_high': 0.25, # 距52週高點 ≤ 25%
    'min_distance_to_52w_low': None,   # 移除限制  # 距52週低點 ≥ 25%
}
