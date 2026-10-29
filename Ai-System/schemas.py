"""
Pydantic Request and Response Schemas for EHR NEXUS AI Microservice.
"""

from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field, StrictBool

class CorrelateRequest(BaseModel):
    patient: Dict[str, Any] = Field(default_factory=dict, description="Patient demographics and vitals")
    history: List[Any] = Field(default_factory=list, description="Historical patient consultation notes/diagnoses")
    current: Dict[str, Any] = Field(default_factory=dict, description="Current consultation SOAP notes and active vitals")

class MedicationCheckRequest(BaseModel):
    new_medications: List[Any] = Field(default_factory=list, description="Structured proposed ingredients and regimen")
    current_medications: List[Any] = Field(default_factory=list, description="Active patient medications")
    allergies: List[Any] = Field(default_factory=list, description="Documented substances, reactions and severity")

class AlertsRequest(BaseModel):
    patient_data: Dict[str, Any] = Field(default_factory=dict, description="Patient vitals and problem lists")

class SuggestRequest(BaseModel):
    field: str = Field(description="SOAP field to generate suggestion for (assessment, plan)")
    patient: Dict[str, Any] = Field(default_factory=dict, description="Patient demographics")
    soap: Dict[str, Any] = Field(default_factory=dict, description="Current SOAP note context")

class LabDocumentRequest(BaseModel):
    text_content: str = Field(max_length=200000, description="Raw text content extracted from document OCR")

class News2Request(BaseModel):
    vitals: Dict[str, Any] = Field(default_factory=dict, description="Patient vital signs")

class QsofaRequest(BaseModel):
    vitals: Dict[str, Any] = Field(default_factory=dict, description="Patient vital signs")
    mental_status: Optional[str | bool] = Field(default=None, description="Explicit normal/altered mental status")

class AscvdRequest(BaseModel):
    age: Optional[int] = Field(default=None, description="Patient age; PCE eligibility is 40-79")
    gender: Optional[str] = Field(default=None, description="Biological sex ('Male' or 'Female')")
    systolic: Optional[int] = Field(default=None, ge=90, le=200, description="Systolic blood pressure in mmHg")
    total_chol: Optional[float] = Field(default=None, description="Total cholesterol in the explicitly selected unit")
    hdl_chol: Optional[float] = Field(default=None, description="HDL cholesterol in the explicitly selected unit")
    is_smoker: Optional[StrictBool] = Field(default=None, description="Current smoker status")
    has_diabetes: Optional[StrictBool] = Field(default=None, description="Documented diabetes status")
    on_bp_meds: Optional[StrictBool] = Field(default=None, description="Treated for hypertension")
    population: Optional[str] = None
    has_ascvd: Optional[StrictBool] = None
    cholesterol_unit: str = 'mg/dL'
