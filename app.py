import streamlit as st
import pandas as pd
import os
import tempfile
import humanize
from datetime import timedelta
from dotenv import load_dotenv
import asyncio
from tools.quant_tools import delivery_reliability_tool, quality_score_tool, order_fulfillment_tool
from tools.qual_tools import get_simple_avg_response_time, evaluate_vendor_communications
from tools.contract_tools import parse_all_contracts
from tools.risk_tools import analyze_risk_and_trend
from tools.recommendation_tools import generate_strategic_recommendation
from tools.email_tools import generate_all_emails

load_dotenv()

def format_duration(hours):
    if pd.isna(hours) or hours == 0:
        return "0 minutes"
    delta = timedelta(hours=hours)
    return humanize.precisedelta(delta, minimum_unit="minutes")

def main():
    st.set_page_config(page_title="Vendor Quantitative & Qualitative Scoring", layout="wide")
    st.title("🛡️ Project Prahari: Vendor Scoring Dashboard")

    st.sidebar.header("Configuration")
    # Provide input for Groq API Key
    groq_api_key = st.sidebar.text_input("Groq API Key", type="password", value=os.getenv("GROQ_API_KEY", ""))
    
    # Toggle for local vs cloud LLM for the recommendation node
    use_local_llm = st.sidebar.checkbox("Use Local LLM (Ollama deepseek-v3.1:671b-cloud)", value=True)

    st.markdown("Upload the **BuildRight_Vendor_Data.xlsx**, **communication_logs.csv**, and provide the **Contracts Folder Path**.")
    
    col1, col2, col3 = st.columns(3)
    with col1:
        uploaded_excel = st.file_uploader("Upload Excel (Data)", type=["xlsx", "xls"])
    with col2:
        uploaded_csv = st.file_uploader("Upload Logs (CSV)", type=["csv"])
    with col3:
        uploaded_contracts = st.file_uploader("Upload Contracts (.txt files)", type=["txt"], accept_multiple_files=True)
    
    if uploaded_excel is not None:
        try:
            excel_data = pd.read_excel(uploaded_excel, sheet_name=None)
            
            if 'vendor_master' not in excel_data or 'purchase_orders' not in excel_data:
                st.error("Missing required sheets: 'vendor_master' or 'purchase_orders' in Excel.")
                return
                
            vendor_master_df = excel_data['vendor_master']
            po_df = excel_data['purchase_orders']
            
            if 'qty_defective' not in po_df.columns and 'quality_inspections' in excel_data:
                qi_df = excel_data['quality_inspections']
                po_col = 'po_number' if 'po_number' in po_df.columns else po_df.columns[0]
                qi_po_col = 'po_number' if 'po_number' in qi_df.columns else qi_df.columns[0]
                
                qi_grouped = qi_df.groupby(qi_po_col)['qty_defective'].sum().reset_index()
                qi_grouped = qi_grouped.rename(columns={qi_po_col: 'po_number'})
                po_df = po_df.rename(columns={po_col: 'po_number'})
                
                po_df = pd.merge(po_df, qi_grouped, on='po_number', how='left')
                po_df['qty_defective'] = po_df['qty_defective'].fillna(0)
                
            if 'qty_defective' not in po_df.columns:
                po_df['qty_defective'] = 0
            
            vendor_id_col = 'vendor_id'
            if vendor_id_col not in vendor_master_df.columns:
                candidates = [col for col in vendor_master_df.columns if 'id' in col.lower() and 'vendor' in col.lower()]
                vendor_id_col = candidates[0] if candidates else vendor_master_df.columns[0]
                
            vendor_ids = vendor_master_df[vendor_id_col].dropna().unique()
            
            comms_df = None
            if uploaded_csv is not None:
                comms_df = pd.read_csv(uploaded_csv)
            
            st.success(f"Data loaded! Found {len(vendor_ids)} vendors. Computing scores...")
            
            if uploaded_csv is not None and not groq_api_key:
                st.warning("⚠️ Groq API Key is required for Substantive Responsiveness Analysis. Please enter it in the sidebar.")
            
            contract_data = {}
            if uploaded_contracts and groq_api_key:
                with st.spinner("Parsing Contracts Asynchronously..."):
                    # Save to a secure temporary directory so the tool can parse them
                    with tempfile.TemporaryDirectory() as tmpdirname:
                        for uf in uploaded_contracts:
                            file_path = os.path.join(tmpdirname, uf.name)
                            with open(file_path, "wb") as f:
                                f.write(uf.getbuffer())
                                
                        contract_data = parse_all_contracts.func(tmpdirname, groq_api_key)
            elif uploaded_contracts and not groq_api_key:
                st.warning("⚠️ Groq API Key is required to parse contracts.")
            
            results = []
            with st.spinner("Processing vendors..."):
                for v_id in vendor_ids:
                    # Quant Tools
                    delivery = delivery_reliability_tool.func(vendor_id=str(v_id), po_df=po_df)
                    quality = quality_score_tool.func(vendor_id=str(v_id), po_df=po_df)
                    fulfillment = order_fulfillment_tool.func(vendor_id=str(v_id), po_df=po_df)
                    
                    row_data = {
                        "Vendor ID": v_id,
                        "Delivery Score (/25)": round(delivery['calculated_score'], 2),
                        "Quality Score (/30)": round(quality['calculated_score'], 2),
                        "Fulfillment Score (/20)": round(fulfillment['calculated_score'], 2),
                    }
                    
                    # Qual Tools
                    red_flags = []
                    if comms_df is not None:
                        simple_avg = get_simple_avg_response_time.func(vendor_id=str(v_id), comms_df=comms_df)
                        avg_hrs = simple_avg['avg_response_hours']
                        row_data["Avg Response"] = format_duration(avg_hrs)
                        
                        if groq_api_key:
                            qual_eval = evaluate_vendor_communications.func(
                                vendor_id=str(v_id), 
                                comms_df=comms_df, 
                                avg_response_hours=avg_hrs, 
                                groq_api_key=groq_api_key
                            )
                            row_data["Qual Score (/25)"] = round(qual_eval.get('composite_responsiveness_score', 0.0), 2)
                            row_data["Trajectory"] = qual_eval.get('trajectory', 'Steady')
                            
                            red_flags = qual_eval.get('red_flags', [])
                            row_data["Red Flags"] = ", ".join(red_flags) if red_flags else "None"
                            row_data["Ownership Assessment"] = qual_eval.get('ownership_assessment', 'N/A')
                            row_data["Justification"] = qual_eval.get('justification', 'N/A')
                            
                            # Total logic changes: 100 points total
                            row_data["Total Score (/100)"] = round(
                                delivery['calculated_score'] + 
                                quality['calculated_score'] + 
                                fulfillment['calculated_score'] + 
                                qual_eval.get('composite_responsiveness_score', 0.0), 2
                            )
                        else:
                            row_data["Total Score (Quant only /75)"] = round(
                                delivery['calculated_score'] + 
                                quality['calculated_score'] + 
                                fulfillment['calculated_score'], 2
                            )
                    else:
                        row_data["Total Score (Quant only /75)"] = round(
                            delivery['calculated_score'] + 
                            quality['calculated_score'] + 
                            fulfillment['calculated_score'], 2
                        )
                        
                    # Extract Total Score for Risk Tool
                    total_score = row_data.get("Total Score (/100)", row_data.get("Total Score (Quant only /75)", 0))
                        
                    # Contract Insights
                    if v_id in contract_data:
                        c_info = contract_data[v_id]
                        c_terms = c_info.get("contract_terms", {})
                        c_flags = c_info.get("risk_flags", [])
                        
                        insights = []
                        if c_flags:
                            insights.append("🚨 " + ", ".join(c_flags))
                            
                        excl = c_terms.get("exclusivity_obligations")
                        if excl and str(excl).lower() not in ["none", "null", "n/a", "false", ""]:
                            insights.append(f"Exclusivity: {excl}")
                            
                        expiry = c_terms.get("expiry_date")
                        if expiry:
                            insights.append(f"Expires: {expiry}")
                            
                        row_data["Contract Insights"] = " | ".join(insights) if insights else "Standard Terms"
                        row_data["Annual Rev (INR)"] = c_terms.get("annual_value_inr", "Not Mentioned in Contract")
                        row_data["Start Date"] = c_terms.get("start_date", "Not Mentioned in Contract")
                        row_data["Expiry Date"] = c_terms.get("expiry_date", "Not Mentioned in Contract")
                    elif uploaded_contracts:
                        row_data["Contract Insights"] = "No Contract Uploaded for Vendor"
                        row_data["Annual Rev (INR)"] = "N/A"
                        row_data["Start Date"] = "N/A"
                        row_data["Expiry Date"] = "N/A"
                    else:
                        row_data["Contract Insights"] = "N/A (Contracts Not Uploaded)"
                        row_data["Annual Rev (INR)"] = "N/A"
                        row_data["Start Date"] = "N/A"
                        row_data["Expiry Date"] = "N/A"
                        
                    # Risk and Trend Analysis
                    c_terms = contract_data.get(v_id, {}).get("contract_terms", {})
                    risk_eval = analyze_risk_and_trend.func(
                        vendor_id=str(v_id),
                        po_df=po_df,
                        composite_score=total_score,
                        comms_red_flags=red_flags,
                        contract_terms=c_terms
                    )
                    
                    row_data["Trend"] = risk_eval["trend"]
                    if risk_eval["is_high_risk"]:
                        row_data["Risk Assessment"] = "🔴 HIGH RISK: " + "; ".join(risk_eval["risk_reasons"])
                    else:
                        row_data["Risk Assessment"] = "🟢 OK"
                        
                    # Strategic Recommendation
                    rec = generate_strategic_recommendation.func(
                        vendor_id=str(v_id),
                        composite_score=total_score,
                        trend=risk_eval["trend"],
                        is_high_risk=risk_eval["is_high_risk"],
                        risk_reasons=risk_eval["risk_reasons"],
                        comms_red_flags=red_flags,
                        contract_terms=c_terms,
                        groq_api_key=groq_api_key,
                        use_local_llm=use_local_llm
                    )
                    
                    row_data["Final Verdict"] = rec["recommendation_label"]
                    justification = rec["justification_text"]
                    if rec["proposed_terms"]:
                        justification += " | Proposed Terms: " + ", ".join(rec["proposed_terms"])
                    row_data["Next Step"] = justification
                    
                    # Prepare for Data Editor
                    row_data["Action"] = row_data["Final Verdict"]
                    row_data["Comments"] = ""
                        
                    results.append(row_data)
                
            results_df = pd.DataFrame(results)
            
            # Configure Data Editor
            st.markdown("---")
            st.subheader("Human-in-the-Loop Override & Actions")
            st.markdown("Review the AI recommendations below. You can **override the Action** and **add specific instructions** before generating emails.")
            
            column_config = {
                "Action": st.column_config.SelectboxColumn(
                    "Action",
                    help="Override the AI's recommendation",
                    options=["Renew", "Renew with Conditions", "Renegotiate", "Terminate"],
                    required=True
                ),
                "Comments": st.column_config.TextColumn(
                    "CPO Comments",
                    help="Optional specific instructions for the email",
                    default=""
                )
            }
            # Lock all original columns
            disabled_cols = [col for col in results_df.columns if col not in ["Action", "Comments"]]
            
            edited_df = st.data_editor(
                results_df,
                column_config=column_config,
                disabled=disabled_cols,
                use_container_width=True,
                key="vendor_editor"
            )
            
            # Action Trigger
            if st.button("Generate Draft Emails", type="primary"):
                with st.spinner("Generating highly tailored, time-efficient emails asynchronously..."):
                    # Execute hybrid async LLM generation
                    email_results = asyncio.run(generate_all_emails(
                        edited_df=edited_df,
                        contract_data=contract_data,
                        groq_api_key=groq_api_key,
                        use_local_llm=use_local_llm
                    ))
                    
                    # Store generated emails back into the dataframe
                    final_df = edited_df.copy()
                    final_df["Generated Email Draft"] = final_df["Vendor ID"].map(email_results)
                    
                    st.success("Emails generated successfully in a new column!")
                    
                    # Display the final table with the new email column
                    st.dataframe(final_df, use_container_width=True)
                    
                    # Also render them nicely via expanders for immediate readability
                    st.markdown("### Email Previews")
                    for _, row in final_df.iterrows():
                        v_id = row['Vendor ID']
                        action = row['Action']
                        with st.expander(f"Draft Email: {v_id} - {action}"):
                            st.write(row["Generated Email Draft"])
            
        except Exception as e:
            st.error(f"Error processing data: {e}")

if __name__ == "__main__":
    main()
