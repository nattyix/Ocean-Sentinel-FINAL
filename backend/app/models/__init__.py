"""Import every ORM model so Base.metadata is fully populated.

Required for two things: Alembic autogenerate (alembic/env.py imports
this package) and SQLAlchemy resolving the string-based relationship()
forward references between modules (e.g. SensorMetadata <-> WaveMeasurement).
"""

from app.models.anomaly import AnomalyEvent, PredictionHistory
from app.models.alert import AlertRecord
from app.models.communication import CommunicationEvent, CommunicationFeature
from app.models.fusion import FusionResultRecord
from app.models.geomagnetic import GeomagneticFeature, GeomagneticMeasurement
from app.models.hardware import HardwareCommandRecord, HardwareTelemetryRecord
from app.models.image import OceanImage
from app.models.sensor import SensorMetadata
from app.models.wave import WaveFeature, WaveMeasurement

__all__ = [
    "AnomalyEvent",
    "AlertRecord",
    "PredictionHistory",
    "CommunicationEvent",
    "CommunicationFeature",
    "FusionResultRecord",
    "GeomagneticFeature",
    "GeomagneticMeasurement",
    "HardwareCommandRecord",
    "HardwareTelemetryRecord",
    "OceanImage",
    "SensorMetadata",
    "WaveFeature",
    "WaveMeasurement",
]
