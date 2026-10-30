import time
from typing import Dict, Any, List
from app.agents.state import AuroraAgentState
from app.services.dataset_service import dataset_service
from app.services.gemini_client import gemini_service
from app.utils.logger import logger


async def analyst_node(state: AuroraAgentState) -> Dict[str, Any]:
    """
    Statistical Analyst Node:
    Performs data science computations (Pandas descriptive stats, Scikit-Learn KMeans clustering, correlations)
    and extracts empirical findings.
    """
    start_time = time.time()
    query = state.get("query", "")
    dataset_name = state.get("dataset_name", "sample_orders.csv")
    traces = list(state.get("traces", []))
    gemini_used = state.get("gemini_used", False)

    logger.info(f"[Analyst Node] Executing statistical computations on '{dataset_name}'")

    findings: List[Dict[str, Any]] = []
    observations: List[str] = []

    try:
        overview = dataset_service.get_analytics_overview(dataset_name)
        clustering = dataset_service.perform_cluster_segmentation(dataset_name, n_clusters=3)
        summary = dataset_service.get_summary(dataset_name)

        # 1. Core KPIs
        findings.append({
            "dimension": "Order Volume & Revenue",
            "metric": "total_revenue",
            "value": f"R$ {overview.total_revenue:,.2f}",
            "sample_size": overview.total_orders,
            "avg_order_value": f"R$ {overview.average_order_value:,.2f}",
        })
        observations.append(
            f"Analyzed {overview.total_orders} orders generating R$ {overview.total_revenue:,.2f} total GMV."
        )

        # 2. Logistics & Customer Experience
        findings.append({
            "dimension": "Logistics & Satisfaction",
            "metric": "delivery_satisfaction",
            "avg_delivery_days": f"{overview.average_delivery_days} days",
            "avg_review_score": f"{overview.average_review_score} / 5.0",
        })
        observations.append(
            f"Mean delivery duration is {overview.average_delivery_days} days with average satisfaction of {overview.average_review_score}/5."
        )

        # 3. Behavioral Clusters (Scikit-Learn)
        if clustering.get("status") == "success":
            findings.append({
                "dimension": "Scikit-Learn Clustering Segments",
                "metric": "kmeans_clusters",
                "clusters": clustering.get("segments", []),
            })
            observations.append(
                f"Discovered {len(clustering.get('segments', []))} distinct behavioral clusters based on order value and transit duration."
            )

        # 4. Correlation Analysis
        if "delivery_days" in summary.correlations and "review_score" in summary.correlations["delivery_days"]:
            corr_val = summary.correlations["delivery_days"]["review_score"]
            findings.append({
                "dimension": "Correlation Analysis",
                "metric": "delivery_vs_satisfaction_corr",
                "pearson_r": corr_val,
                "interpretation": "Negative correlation indicates longer delivery times correlate with lower customer review scores."
                if corr_val < 0 else "Neutral or positive correlation.",
            })
            observations.append(f"Correlation between transit days and review score is {corr_val}.")

    except Exception as e:
        logger.error(f"[Analyst Node] Analysis failed: {e}", exc_info=True)
        findings.append({"error": str(e)})
        observations.append(f"Error during analysis: {e}")

    thought = "Completed empirical Pandas statistical aggregation and Scikit-Learn unsupervised clustering."

    if gemini_service.is_configured:
        prompt = f"""
Query: "{query}"
Empirical Findings:
{findings}

Observations:
{observations}

Analyze these numerical findings in the context of the user query. Extract 2-3 concise, rigorous data-backed analytical deductions.
"""
        try:
            ai_insights = await gemini_service.generate_text(
                prompt=prompt,
                system_instruction="You are an empirical senior business intelligence analyst interpreting statistical model outputs.",
            )
            gemini_used = True
            observations.append(f"Gemini LLM deduction: {ai_insights.strip()}")
            thought = "Empirical statistics successfully enriched with real Gemini LLM causal reasoning."
        except Exception as e:
            logger.warning(f"[Analyst Node] Gemini deduction failed: {e}")

    duration_ms = round((time.time() - start_time) * 1000, 2)
    step_trace = {
        "step_number": 2,
        "agent_role": "analyst",
        "thought_process": thought,
        "action_taken": "Calculated descriptive statistics, correlation matrix, and Scikit-Learn KMeans segments",
        "observation_data": f"{len(findings)} metric groups analyzed across {len(observations)} observations",
        "execution_time_ms": duration_ms,
    }
    traces.append(step_trace)

    return {
        "current_step": 2,
        "statistical_findings": findings,
        "observations": observations,
        "traces": traces,
        "gemini_used": gemini_used,
    }
