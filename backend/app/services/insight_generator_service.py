import json
import re
from typing import Any, Dict, List, Optional
from app.services.gemini_client import gemini_service
from app.utils.logger import logger

# Verified 27 Brazilian Federated States (UFs) stored in aurora.db
BRAZILIAN_STATES: Dict[str, str] = {
    "AC": "Acre",
    "AL": "Alagoas",
    "AM": "Amazonas",
    "AP": "Amapá",
    "BA": "Bahia",
    "CE": "Ceará",
    "DF": "Distrito Federal",
    "ES": "Espírito Santo",
    "GO": "Goiás",
    "MA": "Maranhão",
    "MG": "Minas Gerais",
    "MS": "Mato Grosso do Sul",
    "MT": "Mato Grosso",
    "PA": "Pará",
    "PB": "Paraíba",
    "PE": "Pernambuco",
    "PI": "Piauí",
    "PR": "Paraná",
    "RJ": "Rio de Janeiro",
    "RN": "Rio Grande do Norte",
    "RO": "Rondônia",
    "RR": "Roraima",
    "RS": "Rio Grande do Sul",
    "SC": "Santa Catarina",
    "SE": "Sergipe",
    "SP": "São Paulo",
    "TO": "Tocantins",
}


def format_state_label(code: str) -> str:
    """Expands a 2-letter Brazilian state code to 'State Name (CODE)', e.g. 'SP' -> 'São Paulo (SP)'."""
    if not code:
        return ""
    upper = code.strip().upper()
    full_name = BRAZILIAN_STATES.get(upper)
    if full_name:
        return f"{full_name} ({upper})"
    return code


def expand_state_mentions_in_text(text: str) -> str:
    """Ensures raw state codes like ' SP ' or 'RJ ' in sentences are cleanly expanded to 'São Paulo (SP)'."""
    if not text:
        return text
    for code, full_name in BRAZILIAN_STATES.items():
        pattern = rf"(?<!{re.escape(full_name)} \()\b{code}\b(?!\))"
        text = re.sub(pattern, f"{full_name} ({code})", text)
    return text


class InsightGeneratorService:
    """
    Synthesizes empirical statistical analysis from Pandas and raw SQL results into
    rigorous, executive-grade business insights using Google Gemini.
    """

    SYSTEM_INSTRUCTION = """You are AURORA's Senior Lead Data Analyst and Business Intelligence Strategist for the Brazilian Olist E-commerce platform.
Your mission is to interpret empirical database query results and statistical computations to deliver precise, actionable, executive-grade business insights.

CRITICAL ANALYTICAL PRINCIPLES & GUARDRAILS:
1. STRICT EMPIRICAL GROUNDING: Never invent, extrapolate, or hallucinate metrics, percentages, currency values, or conclusions not directly present in the provided SQL results or statistical summary.
2. PRECISE DIRECT ANSWER: The direct answer must immediately answer the user's question in 1–2 concise sentences with the exact primary numbers.
3. BULLET-PROOF OBSERVATIONS: Provide 3–5 key insights. Every insight MUST cite specific numerical evidence (e.g. dollar amounts, counts, percentages, ratios) from the data.
4. NO UNFOUNDED CAUSATION: Distinguish correlation and observation from causation. Do not claim cause-and-effect unless empirical evidence is present.
5. DATA LIMITATIONS: If data is insufficient, zero rows are returned, or metrics are skewed, explicitly state this limitation.
6. DOMAIN CONTEXT:
   - Currency is in Brazilian Real (R$ or $).
   - Olist is a marketplace connecting sellers and customers across 27 Brazilian states.
   - Brazilian States: Always refer to Brazilian states using the verified format 'State Name (CODE)' (e.g., 'São Paulo (SP)', 'Rio de Janeiro (RJ)', 'Minas Gerais (MG)', 'Rio Grande do Sul (RS)', 'Paraná (PR)') instead of raw abbreviations.
7. OUTPUT FORMAT: You must output ONLY a valid JSON object matching the following structure:
{
  "direct_answer": "...",
  "key_insights": [
    "...",
    "...",
    "..."
  ],
  "business_implications": [
    "...",
    "..."
  ],
  "trends_and_patterns": "...",
  "anomalies": [
    "..."
  ],
  "suggested_questions": [
    "...",
    "...",
    "..."
  ]
}
Do not include any text, markdown code blocks, or commentary outside this JSON object.
"""

    async def generate_insights(
        self,
        question: str,
        sql: str,
        records: List[Dict[str, Any]],
        analysis: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        Generates structured AI business insights based on the query results and Pandas statistical analysis.
        """
        # Handle zero records case gracefully
        if not records or analysis.get("row_count", 0) == 0:
            return {
                "direct_answer": f"The query executed successfully but returned 0 records for the question: '{question}'.",
                "key_insights": [
                    "No data points match the specified criteria in the Olist database.",
                    "Verify filter parameters, date ranges, or category spelling.",
                ],
                "business_implications": [
                    "Assess whether this reflects zero operational activity or missing historical records.",
                ],
                "trends_and_patterns": "Insufficient data to compute trend trajectory.",
                "anomalies": [],
                "suggested_questions": [
                    "What are the available date ranges in the orders table?",
                    "Which product categories exist in the database?",
                    "What are the active customer states?",
                ],
            }

        # Truncate sample records for prompt context if large
        sample_records = records[:12]

        prompt = f"""Business Question: "{question}"

Executed SQLite SQL Query:
{sql}

Sample Query Results (Showing {len(sample_records)} of {len(records)} rows):
{json.dumps(sample_records, indent=2, default=str)}

Pandas Statistical Analysis Summary:
{json.dumps(analysis, indent=2, default=str)}

Generate the structured JSON analysis adhering strictly to the system instruction principles.
"""

        try:
            raw_response = await gemini_service.generate_text(
                prompt=prompt,
                system_instruction=self.SYSTEM_INSTRUCTION,
                temperature=0.1,
            )

            parsed = self._parse_json_response(raw_response)
            return parsed

        except Exception as e:
            logger.error(f"Error generating AI insights with Gemini: {e}", exc_info=True)
            # Fallback deterministic summary if LLM call fails
            return self._build_deterministic_fallback(question, records, analysis)

    def _parse_json_response(self, text: str) -> Dict[str, Any]:
        """
        Strips markdown wrappers and parses the JSON response from Gemini.
        """
        cleaned = text.strip()
        if cleaned.startswith("```"):
            cleaned = cleaned.split("\n", 1)[1]
            if cleaned.endswith("```"):
                cleaned = cleaned.rsplit("```", 1)[0]
        cleaned = cleaned.strip()

        # Extract JSON object substring if extra characters exist
        json_match = re.search(r"\{.*\}", cleaned, re.DOTALL)
        if json_match:
            cleaned = json_match.group(0)

        data = json.loads(cleaned)

        raw_anomalies = data.get("anomalies", [])
        normalized_anomalies = []
        for item in raw_anomalies:
            if isinstance(item, dict):
                normalized_anomalies.append(item)
            elif isinstance(item, str):
                normalized_anomalies.append({"description": item})
            else:
                normalized_anomalies.append({"description": str(item)})

        raw_direct = data.get("direct_answer", "Analysis completed.")
        expanded_direct = expand_state_mentions_in_text(raw_direct)

        raw_insights = data.get("key_insights", [])
        expanded_insights = [expand_state_mentions_in_text(str(ins)) for ins in raw_insights]

        return {
            "direct_answer": expanded_direct,
            "key_insights": expanded_insights,
            "business_implications": data.get("business_implications", []),
            "trends_and_patterns": data.get("trends_and_patterns", ""),
            "anomalies": normalized_anomalies,
            "suggested_questions": data.get("suggested_questions", []),
        }

    def _build_deterministic_fallback(
        self,
        question: str,
        records: List[Dict[str, Any]],
        analysis: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        Deterministic rule-based fallback if LLM synthesis is temporarily unavailable.
        """
        row_count = len(records)
        numeric_summaries = analysis.get("numeric_summaries", {})
        group_comp = analysis.get("group_comparisons")

        insights = [f"Retrieved {row_count} data records from the Olist SQLite database."]
        expanded_top_label = ""
        top_share = ""
        top_val_str = ""

        if group_comp and group_comp.get("top_contributor"):
            top = group_comp["top_contributor"]
            raw_cat = str(top.get("category", "")).strip()
            expanded_top_label = (
                format_state_label(raw_cat)
                if len(raw_cat) == 2 and raw_cat.upper() in BRAZILIAN_STATES
                else raw_cat.replace("_", " ").title()
            )
            val = top.get("value")
            top_val_str = f"R$ {val:,.2f}" if isinstance(val, (int, float)) and val > 100 else str(val)
            top_share = f"{top.get('share_pct')}%"
            insights.append(
                f"Top contributor is '{expanded_top_label}' with a volume of {top_val_str} ({top_share} of total)."
            )

        for col, stats in list(numeric_summaries.items())[:2]:
            insights.append(
                f"Metric '{col}': mean = {stats.get('mean')}, median = {stats.get('median')}, max = {stats.get('max')}."
            )

        if expanded_top_label:
            direct_answer = f"The primary contributor for '{question}' is {expanded_top_label} with {top_val_str} ({top_share} share across {row_count} records)."
        else:
            direct_answer = f"Analysis based on {row_count} records retrieved for: '{question}'."

        return {
            "direct_answer": direct_answer,
            "key_insights": insights,
            "business_implications": [
                "Review distribution and concentrations for resource allocation.",
            ],
            "trends_and_patterns": "Refer to statistical metrics for trajectory details.",
            "anomalies": [a.get("description", "") for a in analysis.get("anomalies", [])],
            "suggested_questions": [
                "How does this metric break down across states?",
                "What is the month-over-month trend?",
            ],
        }


insight_generator_service = InsightGeneratorService()
