import os
from dotenv import load_dotenv
from langgraph.graph import StateGraph, END
from state import VendorState
from nodes import (
    ingest_data_node,
    quant_scoring_node,
    qual_analysis_node,
    contract_intelligence_node,
    risk_trend_node,
    recommendation_node
)

load_dotenv()

def build_graph():
    """Builds and compiles the LangGraph for vendor recommendation."""
    workflow = StateGraph(VendorState)

    # Add nodes
    workflow.add_node("ingest", ingest_data_node)
    workflow.add_node("quant_scoring", quant_scoring_node)
    workflow.add_node("qual_analysis", qual_analysis_node)
    workflow.add_node("contract_intel", contract_intelligence_node)
    workflow.add_node("risk_trend", risk_trend_node)
    workflow.add_node("recommendation", recommendation_node)

    # Define edges (linear for now, can be parallelized later)
    workflow.set_entry_point("ingest")
    workflow.add_edge("ingest", "quant_scoring")
    workflow.add_edge("quant_scoring", "qual_analysis")
    workflow.add_edge("qual_analysis", "contract_intel")
    workflow.add_edge("contract_intel", "risk_trend")
    workflow.add_edge("risk_trend", "recommendation")
    workflow.add_edge("recommendation", END)

    # Compile the graph
    app = workflow.compile()
    return app

if __name__ == "__main__":
    app = build_graph()
    print("LangGraph compiled successfully. Ready for execution.")
