from langgraph.graph import StateGraph, START, END
from app.agents.state import AuroraAgentState
from app.agents.planner import planner_node
from app.agents.sql_agent_node import sql_agent_node
from app.agents.analyst import analyst_node
from app.agents.insight_generator_node import insight_generator_node
from app.agents.visualization_node import visualization_node
from app.agents.reporter import reporter_node
from app.utils.logger import logger


def build_aurora_workflow():
    """
    Constructs and compiles the comprehensive AURORA LangGraph multi-agent workflow:
    START -> Planner -> SQL Agent -> Analyst -> Insight Generator -> Visualization -> Reporter -> END

    Responsibilities:
    - planner: Evaluates question intent and loads schema context.
    - sql_agent: Generates safe SQL, validates with SQLGlot, executes on SQLite with bounded correction.
    - analyst: Performs Pandas statistical analysis, trends, correlations, and IQR anomaly detection.
    - insight_generator: Synthesizes direct answers, executive observations, and strategic implications with Gemini.
    - visualization: Infers optimal Recharts visual configuration (bar/line/area/pie/kpi).
    - reporter: Compiles final structured response, executive markdown report, and execution metadata.
    """
    logger.info("Building AURORA multi-agent LangGraph workflow...")
    workflow = StateGraph(AuroraAgentState)

    # Register nodes
    workflow.add_node("planner", planner_node)
    workflow.add_node("sql_agent", sql_agent_node)
    workflow.add_node("analyst", analyst_node)
    workflow.add_node("insight_generator", insight_generator_node)
    workflow.add_node("visualization", visualization_node)
    workflow.add_node("reporter", reporter_node)

    # Define sequential orchestration
    workflow.add_edge(START, "planner")
    workflow.add_edge("planner", "sql_agent")
    workflow.add_edge("sql_agent", "analyst")
    workflow.add_edge("analyst", "insight_generator")
    workflow.add_edge("insight_generator", "visualization")
    workflow.add_edge("visualization", "reporter")
    workflow.add_edge("reporter", END)

    compiled = workflow.compile()
    logger.info("AURORA multi-agent LangGraph workflow compiled successfully.")
    return compiled


# Singleton compiled graph
aurora_workflow = build_aurora_workflow()
