# Project Prahari — Dataset

This folder contains the data for the Project Prahari case study. See `Project_Prahari_Case_Study.docx` for the full problem statement.

## Files

| File | Description |
|------|-------------|
| `BuildRight_Vendor_Data.xlsx` | 4 sheets: `purchase_orders` (60 POs), `quality_inspections` (42 records), `market_benchmarks`, `vendor_master` |
| `communication_logs.json` | 18 email threads, 65 messages. Nested structure, recommended for RAG. |
| `communication_logs.csv` | Same data, flattened. One row per message. |
| `contracts/` | 10 contract files in 3 different templates (formal, legal, simple). Your parser must handle all three. |

## Important notes

- **Report date for analysis**: treat as `2025-10-01`. All PO data spans April to September 2025.
- **Trend analysis window**: split POs into H1 (Apr–Jun) and H2 (Jul–Sep) for trend comparison.
- **At least two vendors have red flags planted in their communications.** If your system does not surface them, it is not good enough.
- **At least one contract auto-renews within 60 days of the report date.** Missing this is a hard fail.

## Vendor roster

| ID | Vendor | Category |
|----|--------|----------|
| V001 | Rao Precision Tools Pvt Ltd | Precision Components |
| V002 | Narayan Chemicals Ltd | Industrial Adhesives |
| V003 | Krishna Electrical Components | Electrical Parts |
| V004 | Gupta Packaging Industries | Packaging Materials |
| V005 | Mehta Steel Suppliers | Raw Steel |
| V006 | Bharath Fasteners Co | Fasteners |
| V007 | Suryavanshi Textiles Pvt Ltd | Industrial Canvas & Cloth |
| V008 | Shah Engineering Works | Metal Parts & Assemblies |
| V009 | Desai Castings Pvt Ltd | Cast Metal Parts |
| V010 | Patel Plastics Pvt Ltd | Plastic Components |

Good luck. Build something you would show a real CFO.
