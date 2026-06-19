import os
import asyncio
import json
import re
from datetime import datetime
from typing import Optional, Dict
from pydantic import BaseModel, Field
from groq import AsyncGroq
from langchain_core.tools import tool

class ContractTerms(BaseModel):
    start_date: Optional[str] = Field(default=None, description="YYYY-MM-DD")
    expiry_date: Optional[str] = Field(default=None, description="YYYY-MM-DD")
    annual_value_inr: Optional[float] = None
    payment_terms_days: Optional[int] = None
    notice_period_days: Optional[int] = None
    auto_renew: bool = False
    auto_renew_date: Optional[str] = Field(default=None, description="YYYY-MM-DD or null")
    defect_threshold_percent: Optional[float] = None
    late_delivery_threshold: Optional[str] = None
    penalty_structure: Optional[str] = None
    exclusivity_obligations: Optional[str] = None

async def parse_single_contract(file_path: str, client: AsyncGroq, sem: asyncio.Semaphore) -> tuple:
    """Asynchronously parses a single contract file using Groq."""
    async with sem:
        with open(file_path, 'r', encoding='utf-8') as f:
            content = f.read()
            
        filename = os.path.basename(file_path)
        # Attempt to extract V001 from V001_contract.txt
        match = re.search(r'(V\d{3})', filename)
        vendor_id = match.group(1) if match else filename.split('_')[0]
        
        prompt = f"""
        Act as a strict legal data extractor. Extract the exact terms from the following contract text.
        Return ONLY a JSON object perfectly matching the required schema keys. 
        Do not summarize; extract exact numbers/dates.
        If a date is present but not in YYYY-MM-DD format, convert it to YYYY-MM-DD. 
        If a value is missing, return null.
        
        Required Keys:
        "start_date", "expiry_date", "annual_value_inr", "payment_terms_days", "notice_period_days", 
        "auto_renew", "auto_renew_date", "defect_threshold_percent", "late_delivery_threshold", 
        "penalty_structure", "exclusivity_obligations".

        You are an elite Legal AI Assistant specializing in procurement contract analysis. Your sole purpose is to read unstructured, messy contract text and extract specific commercial terms into a strict JSON format.

### EXTRACTION RULES:
1. You must extract exact dates, numbers, and clauses. Do not summarize or guess.
2. If a specific term or clause does not exist in the text, you MUST return `null` for that field. Do not invent data.
3. Date fields must be strictly formatted as YYYY-MM-DD. If only a month and year are given, default to the 1st of the month.
4. Monetary values must be pure floats (e.g., 45000000.0). Remove commas and currency symbols.

### TARGET FIELDS:
- Start date
- Expiry date
- Annual contract value in INR
- Payment terms in days (integer only, e.g., 30, 45, 60)
- Notice period for termination in days (integer only)
- Auto-renewal flag (boolean: true or false)
- Auto-renewal date (YYYY-MM-DD. If auto-renewal is true but no specific date is mentioned, duplicate the expiry date here. If false, return null)
- Defect rate threshold that triggers penalty clauses (float percentage, e.g., 2.0. If mentioned as 'two percent', convert to 2.0)
- Late delivery threshold (string, e.g., "7 days late")
- Penalty structure (string, exact quote or brief summary of the financial penalty)
- Exclusivity obligations (string, summarize the exclusivity constraint or return null if none)

### OUTPUT CONSTRAINT:
Return ONLY a valid JSON object matching the exact keys required by the system. Do not include markdown formatting (like ```json), conversational text, or preambles.

        
        Contract Text:
        {content}
        """
        
        try:
            response = await client.chat.completions.create(
                model="llama-3.3-70b-versatile",
                messages=[
                    {"role": "system", "content": "You are a JSON-only legal parser. Return only valid JSON."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.0,
                response_format={"type": "json_object"}
            )
            
            response_content = response.choices[0].message.content.strip()
            
            # Clean markdown JSON wrapping if the model ignored response_format
            if response_content.startswith("```json"): response_content = response_content[7:]
            if response_content.startswith("```"): response_content = response_content[3:]
            if response_content.endswith("```"): response_content = response_content[:-3]
            
            raw_data = json.loads(response_content)
            
            # Validate and cast via Pydantic
            terms = ContractTerms(**raw_data).model_dump()
            return vendor_id, terms
            
        except Exception as e:
            return vendor_id, {"error": str(e)}

@tool
def parse_all_contracts(contracts_folder_path: str, groq_api_key: str) -> dict:
    """Parses all .txt contracts in a folder concurrently and checks for urgent renewals."""
    # Since LangGraph tools are often called synchronously by the orchestrator,
    # we bridge the async code here using asyncio.run
    return asyncio.run(_parse_all_contracts_async(contracts_folder_path, groq_api_key))

async def _parse_all_contracts_async(contracts_folder_path: str, groq_api_key: str) -> dict:
    if not os.path.exists(contracts_folder_path):
        return {}
        
    txt_files = [os.path.join(contracts_folder_path, f) for f in os.listdir(contracts_folder_path) if f.endswith('.txt')]
    
    # Restrict concurrent API calls to 5
    sem = asyncio.Semaphore(5)
    
    # Note: Use AsyncGroq for asyncio integration
    client = AsyncGroq(api_key=groq_api_key)
    
    tasks = [parse_single_contract(f, client, sem) for f in txt_files]
    results = await asyncio.gather(*tasks)
    
    final_output = {}
    report_date = datetime(2025, 10, 1)
    
    for vendor_id, terms in results:
        red_flags = []
        
        if "error" not in terms:
            auto_renew = terms.get("auto_renew", False)
            
            if auto_renew:
                # If auto_renew is true but auto_renew_date is null, fallback to expiry_date
                target_date_str = terms.get("auto_renew_date") or terms.get("expiry_date")
                
                if target_date_str and isinstance(target_date_str, str) and target_date_str.strip().upper() not in ["N/A", "NULL", "NONE", ""]:
                    try:
                        # Pure Python Date Math
                        target_date = datetime.strptime(target_date_str.strip(), "%Y-%m-%d")
                        days_diff = (target_date - report_date).days
                        
                        if days_diff <= 60:
                            red_flags.append(f"URGENT: Auto-renews in < 60 days ({target_date_str})")
                    except ValueError:
                        # Graceful fallback if the LLM hallucinated a non-standard date format
                        pass
            
            # Replace missing (null) values with "Not Mentioned in Contract"
            for k, v in terms.items():
                if v is None:
                    terms[k] = "Not Mentioned in Contract"
        else:
            red_flags.append(f"Extraction failed: {terms['error']}")
            
        final_output[vendor_id] = {
            "contract_terms": terms,
            "risk_flags": red_flags
        }
        
    return final_output
