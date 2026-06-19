from typing import TypedDict, List, Dict, Any

class VendorState(TypedDict):
    vendor_id: str
    vendor_name: str
    
    # Ingested Data
    purchase_orders: List[Dict[str, Any]]
    quality_inspections: List[Dict[str, Any]]
    communication_logs: List[Dict[str, Any]]
    contract_text: str
    
    # Quantitative Metrics (100 pts total)
    delivery_score: float      # out of 25
    quality_score: float       # out of 30
    fulfillment_score: float   # out of 20
    responsiveness_score: float # out of 25 (from LLM)
    total_score: float         # out of 100
    
    # Qualitative / LLM Extracted
    qual_signals: Dict[str, Any]
    contract_details: Dict[str, Any]
    
    # Risk and Recommendations
    risk_flags: List[str]
    recommendation: str        # Renew, Renew w/ Conditions, Renegotiate, Terminate
    justification: str
    
    # Output Drafts
    drafted_email: str
    
    # Control flow
    messages: List[Any]
