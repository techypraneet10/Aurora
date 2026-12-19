from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from app.security.auth_service import require_permission
from app.security.rbac import Permission, ServerAccessContext
from app.schemas.sql import (
    SQLAskRequest,
    SQLAskResponse,
    SQLValidateRequest,
    SQLValidateResponse,
    SuggestedQuestion,
)
from app.services.sql_agent import sql_agent
from app.services.sql_validator import sql_validator
from app.utils.logger import logger

router = APIRouter()

SUGGESTED_QUESTIONS: List[SuggestedQuestion] = [
    SuggestedQuestion(
        id="q-top-categories-rev",
        category="Revenue & Products",
        question="Which are the top 10 product categories by revenue?",
        description="Calculates merchandise revenue (SUM(order_items.price)) joined with English category translations.",
        badge="Benchmark Q1",
    ),
    SuggestedQuestion(
        id="q-total-orders",
        category="Volume & Growth",
        question="What is the total number of orders?",
        description="Counts total lifetime orders placed on the Olist marketplace platform.",
        badge="Benchmark Q2",
    ),
    SuggestedQuestion(
        id="q-cancel-rate",
        category="Order Status & Quality",
        question="What percentage of orders were canceled?",
        description="Calculates percentage of total orders marked with canceled status.",
        badge="Benchmark Q3",
    ),
    SuggestedQuestion(
        id="q-avg-review",
        category="Customer Experience",
        question="What is the average customer review score?",
        description="Computes mean customer satisfaction score (1-5 scale) across all reviewed orders.",
        badge="Benchmark Q4",
    ),
    SuggestedQuestion(
        id="q-top-states-sales",
        category="Geographic Performance",
        question="Which states generate the highest sales?",
        description="Aggregates merchandise sales volume grouped by Brazilian customer state.",
        badge="Benchmark Q5",
    ),
    SuggestedQuestion(
        id="q-payment-methods",
        category="Payments & GMV",
        question="What are the total payment values and transaction counts broken down by payment type?",
        description="Aggregates order_payments by payment_type (credit card, boleto, voucher, debit card).",
        badge="Payments",
    ),
    SuggestedQuestion(
        id="q-delivery-freight",
        category="Logistics & Delivery",
        question="What are the top 5 states with the highest average freight cost per item?",
        description="Examines geographic logistics cost burden across customer shipping destinations.",
        badge="Logistics",
    ),
    SuggestedQuestion(
        id="q-review-by-status",
        category="Customer Experience",
        question="What is the average review score for delivered orders compared to canceled orders?",
        description="Quantifies customer sentiment impact based on order fulfillment completion.",
        badge="Reviews",
    ),
]


@router.post(
    "/ask",
    response_model=SQLAskResponse,
    status_code=status.HTTP_200_OK,
    summary="Generate, Validate, and Execute SQL from Natural Language",
    description="""
    Translates a natural language business question into valid SQLite SQL using Gemini and the Olist schema.
    Enforces strict SQLGlot AST validation (read-only SELECT or safe WITH queries only; forbids mutations and multi-statement attacks).
    Executes against the real SQLite database using a read-only connection.
    Includes bounded self-correction if syntax or runtime errors occur.
    """,
)
async def ask_sql(
    request: SQLAskRequest,
    ctx: ServerAccessContext = Depends(require_permission(Permission.INVESTIGATION_CREATE)),
) -> SQLAskResponse:
    """
    Translates natural-language business question to verified SQLite SQL,
    validates with SQLGlot, executes securely, and returns results.
    """
    logger.info(f"Received NL-to-SQL question: '{request.question}' (max_rows={request.max_rows})")

    try:
        result = await sql_agent.ask(
            question=request.question,
            max_rows=request.max_rows or 500,
        )
        return SQLAskResponse(**result)
    except Exception as e:
        logger.error(f"Error in NL-to-SQL endpoint: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to process natural language query: {str(e)}",
        )


@router.post(
    "/validate",
    response_model=SQLValidateResponse,
    summary="Validate SQL Query Security and Syntax",
    description="Validates arbitrary SQL against SQLGlot security policies without executing.",
)
async def validate_sql(
    request: SQLValidateRequest,
    ctx: ServerAccessContext = Depends(require_permission(Permission.INVESTIGATION_CREATE)),
) -> SQLValidateResponse:
    """
    Validates an SQL query against SQLGlot AST safety rules:
    blocks mutations (INSERT/UPDATE/DELETE/DROP/ALTER), multi-statement attacks, and non-SELECTs.
    """
    is_valid, error, parsed_expr = sql_validator.validate(request.sql)
    referenced_tables = list(sql_validator.extract_referenced_tables(parsed_expr)) if parsed_expr else []
    statement_type = parsed_expr.__class__.__name__ if parsed_expr else None

    return SQLValidateResponse(
        sql=sql_validator.clean_sql(request.sql),
        is_valid=is_valid,
        error=error,
        statement_type=statement_type,
        referenced_tables=referenced_tables,
    )


@router.get(
    "/suggested-questions",
    response_model=List[SuggestedQuestion],
    summary="Get Curated Business Questions",
    description="Returns pre-vetted domain business questions for Olist e-commerce analytics.",
)
async def get_suggested_questions(
    ctx: ServerAccessContext = Depends(require_permission(Permission.DATASET_LIST)),
) -> List[SuggestedQuestion]:
    """Returns curated list of suggested business questions."""
    return SUGGESTED_QUESTIONS
