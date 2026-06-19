from state import VendorState

def risk_trend_node(state: VendorState) -> VendorState:
    """Calculates H1 vs H2 deltas and classifies trends to flag risks."""
    print(f"--- Analyzing Risk & Trends for {state['vendor_id']} ---")
    # TODO: Split POs, calculate deltas, apply high risk rules
    return state
