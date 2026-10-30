from langgraph.graph import StateGraph, START, END
from app.agents.state import AuroraAgentState
from app.agents.planner import planner_node
from app.agents.analyst import analyst_node
from app.agents.reporter import reporter_node
from app.utils.logger import logger


def build_aurora_workflow():
    """
    Constructs and compiles the AURORA LangGraph agent workflow:
    START -> Planner -> Analyst -> Reporter -> END
    """
    logger.info("Building AURORA LangGraph state workflow...")
    workflow = StateGraph(AuroraAgentState)

    # Register research agents
    workflow.add_node("planner", planner_node)
    workflow.add_node("analyst", analyst_node)
    workflow.add_node("reporter", reporter_node)

    # Define sequential orchestration
    workflow.add_edge(START, "planner")
    workflow.add_edge("planner", "analyst")
    workflow.add_edge("analyst", "reporter")
    workflow.add_edge("reporter", END)

    compiled = workflow.compile()
    logger.info("AURORA LangGraph workflow compiled successfully.")
    return compiled


# Singleton compiled graph
aurora_workflow = build_aurora_workflow()
