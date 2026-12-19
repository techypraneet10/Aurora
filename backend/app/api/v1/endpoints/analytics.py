from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from app.schemas.analytics import AnalyticsOverview, DatasetSummaryResponse
from app.security.auth_service import require_permission
from app.security.rbac import Permission, ServerAccessContext
from app.services.dataset_service import dataset_service

router = APIRouter()


@router.get("/overview", response_model=AnalyticsOverview, summary="High-level Business Intelligence KPIs")
async def get_overview(
    dataset: str = Query(default="sample_orders.csv"),
    ctx: ServerAccessContext = Depends(require_permission(Permission.METRIC_READ)),
) -> AnalyticsOverview:
    """
    Returns executive-level e-commerce KPIs: GMV revenue, average order value,
    logistics delivery speed, customer satisfaction score, and state distributions.
    """
    try:
        return dataset_service.get_analytics_overview(dataset)
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to calculate overview: {e}")


@router.get("/summary", response_model=DatasetSummaryResponse, summary="Exploratory Data Analysis & Data Profile")
async def get_summary(
    dataset: str = Query(default="sample_orders.csv"),
    ctx: ServerAccessContext = Depends(require_permission(Permission.DATASET_DESCRIBE)),
) -> DatasetSummaryResponse:
    """
    Returns complete dataset schema, missing value statistics, numeric distributions,
    category frequencies, and correlation matrix.
    """
    try:
        return dataset_service.get_summary(dataset)
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to generate summary: {e}")


@router.get("/clustering", summary="Scikit-Learn Machine Learning Segmentation")
async def get_clustering(
    dataset: str = Query(default="sample_orders.csv"),
    clusters: int = Query(default=3, ge=2, le=6),
    ctx: ServerAccessContext = Depends(require_permission(Permission.METRIC_READ)),
) -> Dict[str, Any]:
    """
    Executes unsupervised Scikit-Learn KMeans clustering on customer order metrics
    (payment value, freight ratio, transit days) to discover purchasing segments.
    """
    try:
        return dataset_service.perform_cluster_segmentation(dataset, n_clusters=clusters)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Clustering failed: {e}")


@router.get("/orders", summary="Preview Raw Orders Data")
async def get_orders(
    dataset: str = Query(default="sample_orders.csv"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    ctx: ServerAccessContext = Depends(require_permission(Permission.DATASET_DESCRIBE)),
) -> Dict[str, Any]:
    """
    Returns raw tabular records with pagination for interactive dataset table inspection.
    """
    try:
        df = dataset_service.load_dataset(dataset)
        total = len(df)
        records = df.iloc[offset : offset + limit].to_dict(orient="records")
        return {
            "total": total,
            "limit": limit,
            "offset": offset,
            "records": records,
        }
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to load records: {e}")
