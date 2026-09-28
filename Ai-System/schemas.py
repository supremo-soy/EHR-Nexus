"""
Pydantic Request and Response Schemas for EHR NEXUS AI Microservice.
"""

from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field

class CorrelateRequest(BaseModel):
    patient: Dict[str, Any] = Field(default_factory=dict, description="Patient demographics and vitals")
    history: List[Any] = Field(default_factory=list, description="Historical patient consultation notes/diagnoses")
    current: Dict[str, Any] = Field(default_factory=dict, description="Current consultation SOAP notes and active vitals")

class MedicationCheckRequest(BaseModel):
    new_medications: List[str] = Field(default_factory=list, description="List of proposed new medications")
    current_medications: List[str] = Field(default_factory=list, description="List of active patient medications")
    allergies: List[str] = Field(default_factory=list, description="List of documented patient allergies")

class AlertsRequest(BaseModel):
    patient_data: Dict[str, Any] = Field(default_factory=dict, description="Patient vitals and problem lists")

class SuggestRequest(BaseModel):
    field: str = Field(description="SOAP field to generate suggestion for (assessment, plan)")
    patient: Dict[str, Any] = Field(default_factory=dict, description="Patient demographics")
    soap: Dict[str, Any] = Field(default_factory=dict, description="Current SOAP note context")

class LabDocumentRequest(BaseModel):
    text_content: str = Field(description="Raw text content extracted from document OCR")

class News2Request(BaseModel):
    vitals: Dict[str, Any] = Field(default_factory=dict, description="Patient vital signs")

class QsofaRequest(BaseModel):
    vitals: Dict[str, Any] = Field(default_factory=dict, description="Patient vital signs")
    mental_status: Optional[str] = Field(default=None, description="Clinical description of patient mental status")

class AscvdRequest(BaseModel):
    age: int = Field(ge=20, le=79, description="Patient age (20-79)")
    gender: str = Field(description="Biological sex ('Male' or 'Female')")
    systolic: int = Field(ge=90, le=200, description="Systolic blood pressure in mmHg")
    total_chol: float = Field(ge=130.0, le=320.0, description="Total serum cholesterol in mg/dL")
    hdl_chol: float = Field(ge=20.0, le=100.0, description="HDL cholesterol in mg/dL")
    is_smoker: bool = Field(default=False, description="Current smoker status")
    has_diabetes: bool = Field(default=False, description="Documented diabetes status")
    on_bp_meds: bool = Field(default=False, description="Treated for hypertension")
