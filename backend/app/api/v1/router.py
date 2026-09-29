"""Aggregates all v1 endpoint routers into a single APIRouter."""

from fastapi import APIRouter

from app.api.v1.endpoints import (
    alerts,
    communication,
    datasets,
    fusion,
    geomagnetic,
    hardware,
    health,
    health_data,
    images,
    model_insights,
    navigation,
    predict,
    sentinel_log,
    wave,
)

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(health_data.router)
api_router.include_router(wave.router)
api_router.include_router(geomagnetic.router)
api_router.include_router(communication.router)
api_router.include_router(images.router)
api_router.include_router(datasets.router)
api_router.include_router(predict.router)
api_router.include_router(model_insights.router)
api_router.include_router(fusion.router)
api_router.include_router(alerts.router)
api_router.include_router(hardware.router)
api_router.include_router(navigation.router)
api_router.include_router(sentinel_log.router)
