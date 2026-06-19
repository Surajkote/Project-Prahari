import pandas as pd
import json
import os
from langchain_core.tools import tool
from groq import Groq

def extract_buyer_vendor_pairs(vendor_id: str, comms_df: pd.DataFrame) -> pd.DataFrame:
    """Helper function to extract valid Buyer -> Vendor message pairs."""
    v_df = comms_df[comms_df['vendor_id'] == vendor_id].copy()
    if v_df.empty:
        return pd.DataFrame()
        
    v_df['timestamp'] = pd.to_datetime(v_df['timestamp'])
    v_df = v_df.sort_values(by=['thread_id', 'timestamp'])
    
    # Shift to look at previous row
    v_df['prev_party'] = v_df['from_party'].shift(1)
    v_df['prev_thread'] = v_df['thread_id'].shift(1)
    v_df['prev_time'] = v_df['timestamp'].shift(1)
    v_df['prev_body'] = v_df['body'].shift(1)
    
    # A valid pair: Current is vendor, previous is buyer, same thread
    pairs = v_df[
        (v_df['from_party'] == 'vendor') & 
        (v_df['prev_party'] == 'buyer') & 
        (v_df['thread_id'] == v_df['prev_thread'])
    ].copy()
    
    if not pairs.empty:
        pairs['response_time_hours'] = (pairs['timestamp'] - pairs['prev_time']).dt.total_seconds() / 3600.0
        
    return pairs

@tool
def get_simple_avg_response_time(vendor_id: str, comms_df: pd.DataFrame) -> dict:
    """Calculate the raw average time a vendor takes to reply to a buyer."""
    pairs = extract_buyer_vendor_pairs(vendor_id, comms_df)
    
    if pairs.empty:
        return {'vendor_id': vendor_id, 'avg_response_hours': 0.0, 'total_interactions_counted': 0}
        
    avg_hours = pairs['response_time_hours'].mean()
    total_interactions = len(pairs)
    
    return {
        'vendor_id': vendor_id, 
        'avg_response_hours': avg_hours, 
        'total_interactions_counted': total_interactions
    }

@tool
def evaluate_vendor_communications(vendor_id: str, comms_df: pd.DataFrame, avg_response_hours: float, groq_api_key: str) -> dict:
    """Evaluates the composite responsiveness score using Groq based on 5 qualitative criteria."""
    v_df = comms_df[comms_df['vendor_id'] == vendor_id].copy()
    if v_df.empty:
        return {
            "composite_responsiveness_score": 0.0,
            "trajectory": "Steady",
            "red_flags": ["No communication found"],
            "ownership_assessment": "N/A",
            "justification": "No data available to assess."
        }
    
    # Group the messages chronologically by thread_id and format them into a clean string
    v_df['timestamp'] = pd.to_datetime(v_df['timestamp'])
    v_df = v_df.sort_values(by=['thread_id', 'timestamp'])
    
    formatted_history = ""
    for thread_id, group in v_df.groupby('thread_id', sort=False):
        formatted_history += f"\n--- Thread: {thread_id} ---\n"
        for _, row in group.iterrows():
            party = str(row['from_party']).capitalize()
            time_str = row['timestamp'].strftime('%Y-%m-%d %H:%M')
            body = str(row['body'])
            formatted_history += f"[{time_str}] {party}: {body}\n"
            
    prompt = f"""
    You are a qualitative evaluator analyzing vendor communication logs.
    
    Based on the following thread history and the pre-calculated average response time of {avg_response_hours:.2f} hours, evaluate the vendor across 5 criteria:
    1. Elapsed response time (consider the provided avg time).
    2. Ownership vs. Deflection (takes ownership or shifts blame).
    3. Follow-through on commitments (promises kept).
    4. Red Flags (fraud, inappropriate overtures, blame-shifting, evasion).
    5. Relationship Trajectory (Improving, Steady, Deteriorating).
    
    Calculate a composite_responsiveness_score out of 25 based on these 5 factors.

    Crucial Constraint: If you detect ANY severe ethical, legal, or compliance red flags (such as offering gifts/bribery, ignoring safety issues, or material certification fraud), the composite_responsiveness_score MUST be capped at a maximum of 0 to 2 out of 25, regardless of how fast they responded.
    
    Communication History:
    {formatted_history}
    
    Return ONLY a valid JSON object strictly following this structure:
    {{
      "composite_responsiveness_score": float (0.0 to 25.0),
      "trajectory": "Improving" | "Steady" | "Deteriorating",
      "red_flags": [list of strings with specific quotes if any, else empty list],
      "ownership_assessment": "Brief string",
      "justification": "Brief string explaining the final score"
    }}
    Do not return any conversational text, markdown formatting outside of the JSON object, or preamble. Just the raw JSON.
    """
    
    try:
        client = Groq(api_key=groq_api_key)
        response = client.chat.completions.create(
            model="openai/gpt-oss-120b",
            messages=[
                {"role": "system", "content": "You are a JSON-only API. Return only a valid JSON object without markdown wrappers."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.0,
            response_format={"type": "json_object"}
        )
    except Exception as e:
        # Fallback to standard if structured format fails
        try:
             client = Groq(api_key=groq_api_key)
             response = client.chat.completions.create(
                model="openai/gpt-oss-120b",
                messages=[
                    {"role": "system", "content": "Return only a JSON object."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.0
             )
        except Exception as e2:
             return {
                 "composite_responsiveness_score": 0.0,
                 "trajectory": "Steady",
                 "red_flags": [f"API Error: {str(e2)}"],
                 "ownership_assessment": "N/A",
                 "justification": "API call failed."
             }

    # Extract JSON string
    response_content = response.choices[0].message.content.strip()
    
    # Attempt to clean potential markdown formatting
    if response_content.startswith("```json"):
        response_content = response_content[7:]
    if response_content.startswith("```"):
        response_content = response_content[3:]
    if response_content.endswith("```"):
        response_content = response_content[:-3]
        
    try:
        eval_result = json.loads(response_content)
        
        # Ensure it's a dict
        if not isinstance(eval_result, dict):
            # Try parsing a string if it was somehow double encoded
            if isinstance(eval_result, str):
                eval_result = json.loads(eval_result)
            if not isinstance(eval_result, dict):
                 raise ValueError("LLM did not return a JSON dictionary")
        
        # Ensure keys exist with defaults
        return {
            "composite_responsiveness_score": float(eval_result.get("composite_responsiveness_score", 0.0)),
            "trajectory": str(eval_result.get("trajectory", "Steady")),
            "red_flags": eval_result.get("red_flags", []),
            "ownership_assessment": str(eval_result.get("ownership_assessment", "N/A")),
            "justification": str(eval_result.get("justification", "N/A"))
        }

    except Exception as e:
        return {
            "composite_responsiveness_score": 0.0,
            "trajectory": "Steady",
            "red_flags": [f"JSON Parse Error: {str(e)}"],
            "ownership_assessment": "N/A",
            "justification": f"Failed to parse LLM output: {response_content[:100]}..."
        }
