import pandas as pd
import numpy as np
from langchain_core.tools import tool

@tool
def delivery_reliability_tool(vendor_id: str, po_df: pd.DataFrame) -> dict:
    """
    Calculates the percentage of POs where actual_delivery <= expected_delivery.
    Returns the raw rate, calculated score (out of 25), and source PO IDs.
    """
    # Filter by vendor
    vendor_df = po_df[po_df['vendor_id'] == vendor_id]
    if vendor_df.empty:
        return {"raw_value": 0.0, "calculated_score": 0.0, "source_po_ids": []}
    
    # Ensure datetime format for comparison
    vendor_df = vendor_df.copy()
    vendor_df['actual_delivery'] = pd.to_datetime(vendor_df['actual_delivery'], errors='coerce')
    vendor_df['expected_delivery'] = pd.to_datetime(vendor_df['expected_delivery'], errors='coerce')
    
    # Drop rows with missing dates for safe comparison
    valid_dates_df = vendor_df.dropna(subset=['actual_delivery', 'expected_delivery'])
    total_pos = len(valid_dates_df)
    
    if total_pos == 0:
        return {"raw_value": 0.0, "calculated_score": 0.0, "source_po_ids": vendor_df['po_number'].tolist()}
        
    on_time_pos = len(valid_dates_df[valid_dates_df['actual_delivery'] <= valid_dates_df['expected_delivery']])
    rate = (on_time_pos / total_pos) * 100
    
    # Scoring (Weight 25): >=95% = 25 pts, <=60% = 0 pts
    score = max(0, min(25, 25 * (rate - 60) / (95 - 60)))
    
    return {
        "raw_value": rate,
        "calculated_score": score,
        "source_po_ids": vendor_df['po_number'].tolist()
    }

@tool
def quality_score_tool(vendor_id: str, po_df: pd.DataFrame) -> dict:
    """
    Calculates the defect rate (qty_defective / qty_received).
    Returns the raw defect rate, calculated score (out of 30), and source PO IDs.
    """
    vendor_df = po_df[po_df['vendor_id'] == vendor_id]
    if vendor_df.empty:
        return {"raw_value": 0.0, "calculated_score": 0.0, "source_po_ids": []}
    
    total_received = vendor_df['qty_received'].sum()
    total_defective = vendor_df['qty_defective'].sum()
    
    if total_received == 0:
        return {"raw_value": 0.0, "calculated_score": 0.0, "source_po_ids": vendor_df['po_number'].tolist()}
        
    defect_rate = (total_defective / total_received) * 100
    
    # Scoring (Weight 30): <0.5% = 30 pts, >=5% = 0 pts
    # Interpolation for quality (lower defect rate is better)
    score = max(0, min(30, 30 * (5 - defect_rate) / (5 - 0.5)))
    
    return {
        "raw_value": defect_rate,
        "calculated_score": score,
        "source_po_ids": vendor_df['po_number'].tolist()
    }

@tool
def order_fulfillment_tool(vendor_id: str, po_df: pd.DataFrame) -> dict:
    """
    Calculates the order fulfillment rate (qty_received / qty_ordered).
    Returns the raw rate, calculated score (out of 20), and source PO IDs.
    """
    vendor_df = po_df[po_df['vendor_id'] == vendor_id]
    if vendor_df.empty:
        return {"raw_value": 0.0, "calculated_score": 0.0, "source_po_ids": []}
        
    total_ordered = vendor_df['qty_ordered'].sum()
    total_received = vendor_df['qty_received'].sum()
    
    if total_ordered == 0:
        return {"raw_value": 0.0, "calculated_score": 0.0, "source_po_ids": vendor_df['po_number'].tolist()}
        
    rate = (total_received / total_ordered) * 100
    
    # Scoring (Weight 20): >=99% = 20 pts, <=80% = 0 pts
    score = max(0, min(20, 20 * (rate - 80) / (99 - 80)))
    
    return {
        "raw_value": rate,
        "calculated_score": score,
        "source_po_ids": vendor_df['po_number'].tolist()
    }
