"""
分批建倉機制（Position Sizing for Cheat Entry）
五重防護 — 第四層：資金管理
"""
import logging

logger = logging.getLogger(__name__)


def calculate_cheat_position(
    entry_price,
    current_price,
    pivot,
    total_capital,
    risk_per_trade=0.01,
    stop_loss_pct=0.08
):
    """
    計算偷步形態分批建倉注碼
    
    分批建倉規則：
    1. 偷步信號：建倉 1/3（試探性）
    2. 當股價上升 5% 後：加倉 1/3
    3. 突破 pivot 時：加倉剩餘 1/3
    
    Args:
        entry_price: 偷步入場價
        current_price: 當前股價
        pivot: 突破位（52 週高點）
        total_capital: 總資金
        risk_per_trade: 每筆交易風險（預設 1%）
        stop_loss_pct: 止損百分比（預設 8%）
    
    Returns:
        dict: {
            'position_size': float,  # 當前注碼（股數）
            'position_value': float,  # 當前注碼價值
            'tranche': int,  # 第幾批（1/2/3）
            'reason': str,  # 建倉原因
            'stop_loss': float,  # 止損價
            'next_trigger': float,  # 下一批觸發價
        }
    """
    if entry_price <= 0 or current_price <= 0:
        return None
    
    # 計算每批最大注碼（基於風險）
    risk_amount = total_capital * risk_per_trade
    max_loss_per_share = entry_price * stop_loss_pct
    max_shares = int(risk_amount / max_loss_per_share) if max_loss_per_share > 0 else 0
    
    # 每批注碼
    batch_size = max_shares // 3
    
    if batch_size <= 0:
        return None
    
    # 計算漲幅
    gain_from_entry = (current_price - entry_price) / entry_price
    
    # 判斷當前應該建倉第幾批
    tranche = 1
    reason = 'cheat_entry'
    next_trigger = entry_price * 1.05  # 5% 後加倉
    
    # 檢查是否已上升 5%
    if gain_from_entry >= 0.05:
        tranche = 2
        reason = 'gain_5pct'
        next_trigger = pivot  # 突破 pivot 加倉
    
    # 檢查是否已突破 pivot
    if current_price >= pivot:
        tranche = 3
        reason = 'breakout'
        next_trigger = None  # 已全部建倉
    
    # 計算當前注碼
    position_size = batch_size * tranche
    position_value = position_size * current_price
    
    # 計算止損價
    stop_loss = entry_price * (1 - stop_loss_pct)
    
    # 動態止損（股價上升 5% 後，止損上移至成本價）
    if gain_from_entry >= 0.05:
        stop_loss = max(stop_loss, entry_price)
    
    result = {
        'position_size': position_size,
        'position_value': round(position_value, 2),
        'tranche': tranche,
        'reason': reason,
        'stop_loss': round(stop_loss, 2),
        'next_trigger': round(next_trigger, 2) if next_trigger else None,
        'batch_size': batch_size,
        'gain_from_entry': round(gain_from_entry * 100, 2),
    }
    
    logger.info(f"建倉第 {tranche} 批 — {reason} — {position_size} 股 — 止損 ${stop_loss:.2f}")
    
    return result


def calculate_trailing_stop(entry_price, current_price, initial_stop_pct=0.08):
    """
    計算動態止損（Trailing Stop）
    
    規則：
    - 初始止損：8%
    - 股價上升 5% 後：止損上移至成本價
    - 股價上升 10% 後：止損上移至 +5%
    - 股價上升 15% 後：止損上移至 +10%
    
    Returns:
        float: 止損價
    """
    if entry_price <= 0 or current_price <= 0:
        return 0
    
    gain = (current_price - entry_price) / entry_price
    
    # 初始止損
    stop_loss = entry_price * (1 - initial_stop_pct)
    
    # 動態調整
    if gain >= 0.15:
        stop_loss = entry_price * 1.10  # +10%
    elif gain >= 0.10:
        stop_loss = entry_price * 1.05  # +5%
    elif gain >= 0.05:
        stop_loss = entry_price  # 成本價
    
    return round(stop_loss, 2)
