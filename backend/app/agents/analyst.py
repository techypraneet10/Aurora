import time
from typing import Any, Dict, List
from app.agents.state import AuroraAgentState
from app.services.dataset_service import dataset_service
from app.services.pandas_analysis_service import pandas_analysis_service
from app.utils.logger import logger


async def analyst_node(state: AuroraAgentState) -> Dict[str, Any]:
    """
    Statistical Analyst Node:
    Performs rigorous data analysis using Pandas on actual SQL query results:
    computes summary statistics, group comparisons, period trends, and IQR anomalies.
    Provides backward compatibility for dataset-level profiling.
    """
    start_time = time.time()
    user_question = state.get("user_question") or state.get("query", "")
    records = state.get("query_results", [])
    columns = state.get("columns", [])
    traces = list(state.get("traces", []))
    errors = list(state.get("errors", []))

    logger.info(f"[Analyst Agent] Performing statistical computation on {len(records)} query records.")

    statistical_analysis: Dict[str, Any] = {}
    findings: List[Dict[str, Any]] = []
    observations: List[str] = []

    if records:
        try:
            # 1. Primary Pandas Analysis on live SQL query results
            statistical_analysis = pandas_analysis_service.analyze_query_results(
                records=records,
                columns=columns,
            )

            # Build backward-compatible findings list
            numeric_summaries = statistical_analysis.get("numeric_summaries", {})
            for col, stats in numeric_summaries.items():
                findings.append({
                    "dimension": f"Metric Summary: {col}",
                    "metric": col,
                    "mean": stats.get("mean"),
                    "median": stats.get("median"),
                    "min": stats.get("min"),
                    "max": stats.get("max"),
                    "sum": stats.get("sum"),
                })
                observations.append(
                    f"Column '{col}': mean={stats.get('mean')}, median={stats.get('median')}, sum={stats.get('sum')} across {len(records)} records."
                )

            group_comp = statistical_analysis.get("group_comparisons")
            if group_comp:
                top = group_comp.get("top_contributor")
                if top:
                    findings.append({
                        "dimension": "Top Group Contribution",
                        "category": top.get("category"),
                        "value": top.get("value"),
                        "share_pct": f"{top.get('share_pct')}%",
                    })
                    observations.append(
                        f"Top contributor is '{top.get('category')}' with {top.get('share_pct')}% share of total volume."
                    )

            anomalies = statistical_analysis.get("anomalies", [])
            if anomalies:
                findings.append({
                    "dimension": "IQR Anomaly Detection",
                    "anomaly_count": len(anomalies),
                    "items": anomalies[:5],
                })
                observations.append(
                    f"Detected {len(anomalies)} statistical outlier values using 1.5 * IQR bounds."
                )

            thought = f"Completed Pandas empirical analysis on {len(records)} records."
            action = f"Calculated descriptive statistics across {len(numeric_summaries)} numeric fields and detected {len(anomalies)} outliers."
            obs = f"Analyzed {len(records)} records across {len(columns)} columns."

        except Exception as e:
            logger.error(f"[Analyst Agent] Error during Pandas analysis: {e}", exc_info=True)
            errors.append(f"Analyst Error: {str(e)}")
            statistical_analysis = {"status": "error", "error": str(e), "row_count": len(records)}
            thought = f"Pandas analysis encountered an exception: {str(e)}"
            action = "Handled analysis exception gracefully without terminating workflow."
            obs = f"Error: {str(e)}"

    elif state.get("dataset_name") and not state.get("generated_sql"):
        # Legacy fallback if testing without SQL pipeline
        dataset_name = state.get("dataset_name", "sample_orders.csv")
        try:
            overview = dataset_service.get_analytics_overview(dataset_name)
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
            statistical_analysis = {
                "row_count": overview.total_orders,
                "numeric_summaries": {
                    "total_revenue": {"sum": overview.total_revenue, "mean": overview.average_order_value}
                },
                "anomalies": [],
            }
            thought = "Executed dataset-level profiling fallback."
            action = f"Extracted overview KPIs from {dataset_name}."
            obs = f"Analyzed dataset: {dataset_name}"
        except Exception as e:
            logger.warning(f"[Analyst Agent] Dataset overview fallback failed: {e}")
            statistical_analysis = {"status": "empty", "row_count": 0}
            thought = "No data available."
            action = "No computations performed."
            obs = "Empty dataset"

    else:
        # Zero records or previous SQL error
        statistical_analysis = {
            "status": "empty",
            "row_count": 0,
            "numeric_summaries": {},
            "anomalies": [],
        }
        observations.append("No records available to compute statistical distributions.")
        thought = "Zero records returned by SQL agent. Skipping statistical aggregation."
        action = "Recorded zero records state."
        obs = "No query records."

    duration_ms = round((time.time() - start_time) * 1000, 2)
    step_trace = {
        "step_number": 3,
        "agent_role": "analyst",
        "thought_process": thought,
        "action_taken": action,
        "observation_data": obs,
        "execution_time_ms": duration_ms,
    }
    traces.append(step_trace)

    return {
        "statistical_analysis": statistical_analysis,
        "statistical_findings": findings,
        "observations": observations,
        "current_step": 3,
        "traces": traces,
        "errors": errors,
    }
