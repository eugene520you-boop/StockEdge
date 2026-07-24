"""
StockEdge 警報模組
五重防護機制 — 第四重：自動警報系統
"""
import os
import json
import logging
from datetime import datetime, timedelta
from pathlib import Path

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).parent.parent.parent
ALERT_STATE_FILE = PROJECT_ROOT / 'data' / 'alert_state.json'


class AlertManager:
    """警報管理器"""
    
    def __init__(self):
        self.project_root = PROJECT_ROOT
        self.state_file = ALERT_STATE_FILE
        self.state = self._load_state()
    
    def _load_state(self):
        """載入警報狀態"""
        if self.state_file.exists():
            try:
                with open(self.state_file, 'r') as f:
                    return json.load(f)
            except:
                pass
        return {
            'consecutive_failures': 0,
            'last_success': None,
            'last_failure': None,
            'alerts_sent': []
        }
    
    def _save_state(self):
        """保存警報狀態"""
        self.state_file.parent.mkdir(parents=True, exist_ok=True)
        with open(self.state_file, 'w') as f:
            json.dump(self.state, f, ensure_ascii=False, indent=2)
    
    def record_success(self):
        """記錄成功"""
        self.state['consecutive_failures'] = 0
        self.state['last_success'] = datetime.now().isoformat()
        self._save_state()
        logger.info("記錄掃描成功")
    
    def record_failure(self, reason='unknown'):
        """記錄失敗"""
        self.state['consecutive_failures'] += 1
        self.state['last_failure'] = {
            'time': datetime.now().isoformat(),
            'reason': reason
        }
        self._save_state()
        
        # 根據失敗次數發送警報
        failures = self.state['consecutive_failures']
        
        if failures == 1:
            self._send_alert('warning', f'掃描失敗（第 1 次）: {reason}')
        elif failures == 2:
            self._send_alert('error', f'連續掃描失敗（第 2 次）: {reason}')
        elif failures >= 3:
            self._send_alert('critical', f'連續掃描失敗（第 {failures} 次）: {reason}')
    
    def _send_alert(self, level, message):
        """發送警報"""
        timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        
        # 構建警報訊息
        if level == 'warning':
            icon = '[WARNING]'
        elif level == 'error':
            icon = '[ERROR]'
        else:
            icon = '[CRITICAL]'
        
        alert_msg = f"{icon} StockEdge 警報\n時間: {timestamp}\n{message}"
        
        # 嘗試發送 Telegram
        try:
            from src.notify.telegram import send_message
            result = send_message(alert_msg)
            if result:
                logger.info(f"警報已發送: {level}")
                self.state['alerts_sent'].append({
                    'time': timestamp,
                    'level': level,
                    'message': message,
                    'channel': 'telegram'
                })
                self._save_state()
            else:
                logger.error("Telegram 發送失敗")
                self._save_alert_local(alert_msg)
        except Exception as e:
            logger.error(f"警報發送失敗: {e}")
            self._save_alert_local(alert_msg)
    
    def _save_alert_local(self, message):
        """本地保存警報（Telegram 失敗時備用）"""
        alert_dir = self.project_root / 'logs' / 'alerts'
        alert_dir.mkdir(parents=True, exist_ok=True)
        
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        alert_file = alert_dir / f'alert_{timestamp}.txt'
        
        with open(alert_file, 'w', encoding='utf-8') as f:
            f.write(message)
        
        logger.info(f"警報已本地保存: {alert_file}")
    
    def check_data_anomaly(self, vcp_count, cheat_count, scanned_count):
        """檢查數據異常"""
        anomalies = []
        
        # 掃描數量異常
        if scanned_count < 100:
            anomalies.append(f'掃描數量過少: {scanned_count}')
        
        # 信號數量異常（可能數據源問題）
        if vcp_count == 0 and cheat_count == 0 and scanned_count > 300:
            anomalies.append('全市場無任何信號（可能數據異常）')
        
        if anomalies:
            self._send_alert('warning', '數據異常:\n' + '\n'.join(anomalies))
    
    def get_status(self):
        """獲取當前狀態"""
        return {
            'consecutive_failures': self.state['consecutive_failures'],
            'last_success': self.state['last_success'],
            'last_failure': self.state['last_failure'],
            'recent_alerts': self.state['alerts_sent'][-5:]  # 最近 5 個警報
        }


def send_scan_failure_alert(reason='unknown'):
    """發送掃描失敗警報"""
    manager = AlertManager()
    manager.record_failure(reason)


def send_scan_success():
    """記錄掃描成功"""
    manager = AlertManager()
    manager.record_success()


def check_anomaly(vcp_count, cheat_count, scanned_count):
    """檢查數據異常"""
    manager = AlertManager()
    manager.check_data_anomaly(vcp_count, cheat_count, scanned_count)


if __name__ == '__main__':
    logging.basicConfig(level=logging.INFO)
    
    # 測試警報
    manager = AlertManager()
    print("當前狀態:", manager.get_status())
    
    # 模擬失敗
    manager.record_failure('測試失敗')
    print("記錄失敗後狀態:", manager.get_status())
