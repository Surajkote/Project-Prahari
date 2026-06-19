import asyncio
import pandas as pd
from typing import Dict
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from langchain_ollama import ChatOllama
from langchain_groq import ChatGroq

async def draft_single_email(
    row: pd.Series, 
    contract_data: dict, 
    groq_api_key: str, 
    use_local_llm: bool,
    sem: asyncio.Semaphore
) -> tuple:
    """Async wrapper to generate an email for a single vendor."""
    async with sem:
        vendor_id = row['Vendor ID']
        action = row.get('Action', 'Renew')
        comments = row.get('Comments', '')
        
        # Gather full context for the prompt
        c_info = contract_data.get(vendor_id, {}).get("contract_terms", {})
        notice_period = c_info.get("notice_period_days", "Not Mentioned")
        
        context_str = f"""
        Vendor ID: {vendor_id}
        Total Score: {row.get('Total Score (/100)', row.get('Total Score (Quant only /75)', 'N/A'))}
        Trend: {row.get('Trend', 'N/A')}
        Risk Assessment: {row.get('Risk Assessment', 'N/A')}
        AI Justification & Proposed Terms: {row.get('Next Step', 'N/A')}
        Contract Notice Period: {notice_period} days
        """
        
        system_instruction = "You are an elite Chief Procurement Officer. Draft a formal, complete email to the vendor regarding their performance review and future contract status."
        
        action_instructions = ""
        if action == "Terminate":
            action_instructions = f"Draft a formal termination notice. You MUST reference their exact contract notice period ({notice_period} days). Cite their specific poor performance metrics from the context."
        elif action == "Renegotiate":
            action_instructions = "Draft a formal email proposing a contract renegotiation. You MUST clearly state the proposed terms or concerns from the AI justification."
        elif action == "Renew with Conditions":
            action_instructions = "Draft an email outlining their contract renewal, but make it contingent upon specific improvement conditions and target dates as stated in the AI justification."
        else: # Renew
            action_instructions = "Draft a brief, positive email confirming their contract continuation and thanking them for their strong performance."
            
        cpo_override = f"\nCRITICAL CPO INSTRUCTION: Incorporate this specific instruction into the email: {comments}" if str(comments).strip() else ""
        
        prompt = ChatPromptTemplate.from_messages([
            ("system", system_instruction),
            ("user", "Vendor Context:\n{context}\n\nAction Required: {action}\n\nInstructions: {action_instructions}{cpo_override}\n\nReturn ONLY the email text. Do not include introductory conversational text.")
        ])
        
        if use_local_llm:
            llm = ChatOllama(model="deepseek-v3.1:671b-cloud", temperature=0.2)
        else:
            if not groq_api_key:
                return vendor_id, "Error: Groq API key missing and local LLM not selected."
            llm = ChatGroq(model="llama-3.3-70b-versatile", api_key=groq_api_key, temperature=0.2)
        chain = prompt | llm | StrOutputParser()
        
        try:
            result = await chain.ainvoke({
                "context": context_str,
                "action": action,
                "action_instructions": action_instructions,
                "cpo_override": cpo_override
            })
            return vendor_id, result
        except Exception as e:
            return vendor_id, f"Error generating email: {str(e)}"

async def generate_all_emails(
    edited_df: pd.DataFrame, 
    contract_data: dict, 
    groq_api_key: str, 
    use_local_llm: bool
) -> Dict[str, str]:
    """Orchestrates parallel email generation for all vendors in the dataframe."""
    sem = asyncio.Semaphore(5) # Rate limit concurrency
    tasks = []
    
    for _, row in edited_df.iterrows():
        tasks.append(draft_single_email(row, contract_data, groq_api_key, use_local_llm, sem))
        
    results = await asyncio.gather(*tasks)
    return dict(results)
