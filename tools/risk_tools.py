import pandas as pd
from datetime import datetime
from langchain_core.tools import tool

@tool
def analyze_risk_and_trend(
    vendor_id: str, 
    po_df: pd.DataFrame, 
    composite_score: float, 
    comms_red_flags: list, 
    contract_terms: dict
) -> dict:
    """Computes H1 vs H2 performance trend and evaluates four strict high-risk conditions."""
    v_df = po_df[po_df['vendor_id'] == vendor_id].copy()
    
    if v_df.empty:
        return {
            "vendor_id": vendor_id,
            "trend": "Stable",
            "is_high_risk": False,
            "risk_reasons": ["No purchase order data."],
            "h1_metrics": {"on_time_pct": 0.0, "defect_pct": 0.0, "fulfillment_pct": 0.0},
            "h2_metrics": {"on_time_pct": 0.0, "defect_pct": 0.0, "fulfillment_pct": 0.0}
        }
        
    # 1. Trend Analysis
    if 'order_date' not in v_df.columns:
         v_df['order_date'] = pd.to_datetime('2025-05-01') # Fallback if missing
    else:
         v_df['order_date'] = pd.to_datetime(v_df['order_date'], errors='coerce')
    
    # Dates
    h1_start, h1_end = pd.to_datetime('2025-04-01'), pd.to_datetime('2025-06-30')
    h2_start, h2_end = pd.to_datetime('2025-07-01'), pd.to_datetime('2025-09-30')
    
    h1_df = v_df[(v_df['order_date'] >= h1_start) & (v_df['order_date'] <= h1_end)].copy()
    h2_df = v_df[(v_df['order_date'] >= h2_start) & (v_df['order_date'] <= h2_end)].copy()
    
    def calc_metrics(df):
        total_pos = len(df)
        if total_pos == 0:
            return {"on_time_pct": 0.0, "defect_pct": 0.0, "fulfillment_pct": 0.0}
            
        # Ensure dates for on-time
        df['actual_delivery'] = pd.to_datetime(df['actual_delivery'], errors='coerce')
        df['expected_delivery'] = pd.to_datetime(df['expected_delivery'], errors='coerce')
        valid_dates = df.dropna(subset=['actual_delivery', 'expected_delivery'])
        
        on_time_pos = len(valid_dates[valid_dates['actual_delivery'] <= valid_dates['expected_delivery']])
        on_time_pct = (on_time_pos / len(valid_dates)) * 100 if len(valid_dates) > 0 else 0.0
        
        total_ordered = df['qty_ordered'].sum()
        total_received = df['qty_received'].sum()
        total_defective = df['qty_defective'].sum()
        
        defect_pct = (total_defective / total_received) * 100 if total_received > 0 else 0.0
        fulfillment_pct = (total_received / total_ordered) * 100 if total_ordered > 0 else 0.0
        
        return {"on_time_pct": on_time_pct, "defect_pct": defect_pct, "fulfillment_pct": fulfillment_pct}

    h1_metrics = calc_metrics(h1_df)
    h2_metrics = calc_metrics(h2_df)
    
    # Calculate Deltas
    delta_on_time = h2_metrics["on_time_pct"] - h1_metrics["on_time_pct"]
    delta_defect = h2_metrics["defect_pct"] - h1_metrics["defect_pct"]
    delta_fulfillment = h2_metrics["fulfillment_pct"] - h1_metrics["fulfillment_pct"]
    
    # Classification
    improving_signals = 0
    declining_signals = 0
    
    if delta_on_time > 2.0: improving_signals += 1
    elif delta_on_time < -2.0: declining_signals += 1
    
    if delta_defect < -2.0: improving_signals += 1
    elif delta_defect > 2.0: declining_signals += 1
        
    if delta_fulfillment > 2.0: improving_signals += 1
    elif delta_fulfillment < -2.0: declining_signals += 1
        
    if declining_signals > improving_signals:
        trend = "Declining"
    elif improving_signals > declining_signals:
        trend = "Improving"
    else:
        trend = "Stable"
        
    # 2. High Risk Flags
    is_high_risk = False
    risk_reasons = []
    
    # Cond 1: Score & Trend
    if composite_score < 60 and trend == "Declining":
        is_high_risk = True
        risk_reasons.append("Low composite score (<60) combined with a Declining performance trend.")
        
    # Cond 2: Fraud keywords
    fraud_keywords = ['fraud', 'bribe', 'token', 'discount', 'substitut', 'authentic', 'informally']
    has_fraud = any(kw in str(flag).lower() for flag in comms_red_flags for kw in fraud_keywords)
    if has_fraud:
        is_high_risk = True
        risk_reasons.append("Severe compliance/ethical keyword detected in communications.")
            
    # Cond 3: Urgent Renewal + Low Score
    report_date = datetime(2025, 10, 1)
    auto_renew_date_str = contract_terms.get('auto_renew_date')
    if auto_renew_date_str and isinstance(auto_renew_date_str, str) and auto_renew_date_str.upper() not in ["N/A", "NULL", "NONE", "NOT MENTIONED IN CONTRACT"]:
        try:
            renew_dt = datetime.strptime(auto_renew_date_str.strip(), "%Y-%m-%d")
            days_until_renewal = (renew_dt - report_date).days
            if days_until_renewal <= 45 and composite_score < 70:
                is_high_risk = True
                risk_reasons.append(f"Auto-renews in {days_until_renewal} days but composite score is {composite_score:.1f} (<70).")
        except ValueError:
            pass
            
    # Cond 4: Penalty Breach
    defect_thresh = contract_terms.get('defect_threshold_percent')
    if defect_thresh is not None and str(defect_thresh).upper() != "NOT MENTIONED IN CONTRACT":
        try:
            thresh_val = float(defect_thresh)
            if h2_metrics["defect_pct"] > thresh_val:
                is_high_risk = True
                risk_reasons.append(f"H2 Defect Rate ({h2_metrics['defect_pct']:.1f}%) strictly breached contractual threshold ({thresh_val}%).")
        except (ValueError, TypeError):
            pass
            
    return {
        "vendor_id": vendor_id,
        "trend": trend,
        "is_high_risk": is_high_risk,
        "risk_reasons": risk_reasons,
        "h1_metrics": h1_metrics,
        "h2_metrics": h2_metrics
    }
