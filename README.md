# 🛡️ Project Prahari: Vendor Scoring & Contract Intelligence Dashboard

**Project Prahari** is an intelligent, agent-driven procurement dashboard designed to automate vendor evaluation, risk assessment, and contract lifecycle management. By combining deterministic calculations (quantitative performance) with LLM-powered insights (qualitative communications & contract analysis), Prahari provides a unified "Human-in-the-Loop" dashboard for Chief Procurement Officers (CPOs) to review vendor performance, override actions, and instantly generate tailored business communication drafts.

---

## 🚀 Features

- **Multi-Dimensional Vendor Scoring**:
  - **Quantitative Scoring (75 pts)**: Calculates **Delivery Reliability** (25 pts), **Quality Score** (30 pts), and **Order Fulfillment** (20 pts) using historical PO and inspection datasets.
  - **Qualitative Scoring (25 pts)**: Utilizes LLMs (Groq / Ollama) to analyze communication logs for response latency, communication sentiment, relationship trajectory, and operational red flags.
- **Asynchronous Contract Parser**: Automatically extracts key clauses, annual contract values, exclusivity obligations, and renewal/expiration deadlines from vendor agreements.
- **Automated Risk & Trend Analysis**: Segregates PO data into H1 vs H2, assesses performance trajectories (improving vs declining), and flags high-risk vendors based on combination metrics (e.g. low scores, active red flags, upcoming expirations).
- **Strategic Decision & Negotiation Engine**: Recommends actionable outcomes (Renew, Terminate, Renegotiate, Renew with Conditions) backed by LLM justifications.
- **Human-in-the-Loop Dashboard**: Interactive Streamlit data editor allows procurement team overrides and custom instruction injection.
- **Tailored Email Draft Generation**: Automatically draft contextual vendor emails (notifying of contract termination, scheduling negotiation, or requesting renewal) based on LLM outputs and manual feedback.

---

## 🛠️ Tech Stack

- **Backend Logic / Agents**: LangGraph, LangChain Core, Python-Dotenv
- **User Interface**: Streamlit
- **Data Engineering**: Pandas, OpenPyxl (Excel parsing), Python-Docx
- **LLM Orchestration**: LangChain Groq (Cloud), Ollama (Local LLM fallback)

---

## 📂 Project Structure

```
├── app.py                     # Streamlit dashboard entry point
├── main.py                    # LangGraph workflow definition & entry point
├── requirements.txt           # Package dependencies
├── state.py                   # State variables for LangGraph pipeline
├── project_prahari_data/      # Test data folder (Excel, CSV, txt contracts)
│   ├── BuildRight_Vendor_Data.xlsx
│   ├── communication_logs.csv
│   └── contracts/             # Mock TXT contracts
├── nodes/                     # LangGraph Node Implementations
│   ├── ingest.py
│   ├── quant_scoring.py
│   ├── qual_analysis.py
│   ├── contract_intelligence.py
│   ├── risk_trend.py
│   └── recommendation.py
└── tools/                     # Utility modules for calculations & API integrations
    ├── quant_tools.py
    ├── qual_tools.py
    ├── contract_tools.py
    ├── risk_tools.py
    ├── recommendation_tools.py
    └── email_tools.py
```

---

## 📥 Getting Started

### Prerequisites

Make sure you have **Python 3.10+** and `pip` installed.

### 1. Clone the Repository

```bash
git clone https://github.com/Surajkote/Project-Prahari.git
cd Project-Prahari
```

### 2. Setup a Virtual Environment

Create and activate a virtual environment to isolate project dependencies:

```bash
# macOS/Linux
python3 -m venv venv
source venv/bin/activate

# Windows
python -m venv venv
venv\Scripts\activate
```

### 3. Install Dependencies

Install the required library packages:

```bash
pip install -r requirements.txt
```

### 4. Configure Environment Variables

Create a `.env` file in the root of the project to add your Groq API Key:

```env
GROQ_API_KEY=your_groq_api_key_here
```

*(Alternatively, you can input your Groq API Key directly in the Streamlit Sidebar interface during runtime).*

---

## 🖥️ Running the Application

Start the Streamlit dashboard by running:

```bash
streamlit run app.py
```

### How to use the Dashboard:

1. **API Credentials**: Enter your **Groq API Key** in the sidebar.
2. **Select LLM Preference**: Check or uncheck **Use Local LLM (Ollama)** for the strategic recommendation engine (Ollama defaults to expecting a running `ollama` instance, else Cloud Groq is used).
3. **Upload Dataset**:
   - **Upload Excel (Data)**: Select `project_prahari_data/BuildRight_Vendor_Data.xlsx`.
   - **Upload Logs (CSV)**: Select `project_prahari_data/communication_logs.csv`.
   - **Upload Contracts**: Select all txt files located inside `project_prahari_data/contracts/` (using multiple files select).
4. **Review Results**: Use the interactive table to view metrics, risk flags, and suggested actions.
5. **Override and Comment**: Edit the **Action** column (Renew, Terminate, etc.) or add notes in **CPO Comments**.
6. **Generate Emails**: Click **Generate Draft Emails** to get customized, ready-to-send draft communications for each vendor based on the final decision.
