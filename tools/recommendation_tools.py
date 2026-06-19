import os
import pandas as pd
from typing import List, Optional
from pydantic import BaseModel, Field
from langchain_core.tools import tool
from langchain_core.prompts import ChatPromptTemplate
from langchain_ollama import ChatOllama
from langchain_groq import ChatGroq

class RecommendationOutput(BaseModel):
    justification_text: str = Field(description="2-sentence justification citing specific data")
    proposed_terms: List[str] = Field(default_factory=list, description="List of proposed terms or conditions (empty list if none)")

@tool
def generate_strategic_recommendation(
    vendor_id: str,
    composite_score: float,
    trend: str,
    is_high_risk: bool,
    risk_reasons: List[str],
    comms_red_flags: List[str],
    contract_terms: dict,
    groq_api_key: str = "",
    use_local_llm: bool = True
) -> dict:
    """Generates a hybrid deterministic/LLM strategic recommendation for a vendor."""
    
    # Step 1: Deterministic Classification (Pure Python)
    label = "Renew" # Default
    
    # Check for fraud in red flags
    has_fraud = False
    fraud_keywords = ['fraud', 'bribe', 'token', 'discount', 'substitut', 'authentic', 'informally']
    if any(kw in str(flag).lower() for flag in comms_red_flags for kw in fraud_keywords):
        has_fraud = True
        
    if composite_score < 40 or (is_high_risk and trend == "Declining") or has_fraud:
        label = "Terminate"
    elif 40 <= composite_score < 60:
        label = "Renegotiate"
    elif (60 <= composite_score < 80) or (composite_score >= 80 and len(risk_reasons) > 0):
        label = "Renew with Conditions"
    elif composite_score >= 80 and trend in ["Stable", "Improving"] and not has_fraud and len(risk_reasons) == 0:
        label = "Renew"
        
    # Step 2: Justification Generation (LLM)
    context_str = f"""
    Vendor ID: {vendor_id}
    Composite Score: {composite_score}
    Trend: {trend}
    High Risk: {is_high_risk}
    Risk Reasons: {risk_reasons}
    Communication Red Flags: {comms_red_flags}
    Contract Terms: {contract_terms}
    
    DETERMINISTIC CLASSIFICATION ASSIGNED: {label}
    """
    
    prompt = ChatPromptTemplate.from_messages([
        ("system", "You are an elite procurement strategist. You are provided with a vendor's performance data and a pre-assigned recommendation label. Your job is to output a structured justification based on the provided label."),
        ("user", "Context:\n{context}\n\nInstructions:\n"
                 "If the label is 'Renew with Conditions': List 2-4 specific improvement conditions with target dates based on their weak metrics.\n"
                 "If the label is 'Renegotiate': Propose specific new terms (e.g., price adjustment, shorter notice period).\n"
                 "If the label is 'Terminate' or 'Renew': Write a 2-sentence justification citing specific data (e.g. defect rates, clauses, or scores).\n"
                 "Return ONLY a valid JSON object strictly matching this schema: {{\"justification_text\": \"...\", \"proposed_terms\": []}}")
    ])
    
    # Init Model
    if use_local_llm:
        # Use local Ollama model
        llm = ChatOllama(model="deepseek-v3.1:671b-cloud", temperature=0.0)
    else:
        # Use Groq
        if not groq_api_key:
            return {
                "recommendation_label": label,
                "justification_text": "Error: Groq API key missing and local LLM not selected.",
                "proposed_terms": []
            }
        llm = ChatGroq(model="llama-3.3-70b-versatile", api_key=groq_api_key, temperature=0.0)
        
    structured_llm = llm.with_structured_output(RecommendationOutput)
    chain = prompt | structured_llm
    
    try:
        result = chain.invoke({"context": context_str})
        return {
            "recommendation_label": label,  # Hardcode the deterministic label to ensure accuracy
            "justification_text": result.justification_text,
            "proposed_terms": result.proposed_terms
        }
    except Exception as e:
        return {
            "recommendation_label": label,
            "justification_text": f"Error generating justification: {str(e)}",
            "proposed_terms": []
        }
