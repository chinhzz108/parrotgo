from __future__ import annotations
from typing import Any
from pydantic import BaseModel,Field
class ResolveRequest(BaseModel):
    raw_text:str=Field(min_length=1); reference_date:str="2025-06-30"; trusted_geographic_context:dict[str,Any]|None=None
class Candidate(BaseModel):
    current_unit_code:str; current_unit_name:str; snapshot:str="2025-07-01"; legal_evidence_status:str; location_verification_status:str
class GeocodedCandidate(BaseModel):
    candidate_id:str; provider:str; provider_ref_id:str; display_address:str; historical_address:str|None=None; current_address:str|None=None; latitude:float|None=None; longitude:float|None=None; result_granularity:str; evidence_source:str; confidence_features:dict[str,Any]; location_verification_status:str
class StreetCandidate(BaseModel):
    street_id:str; official_street_name:str; aliases:list[str]=[]; normalized_name:str; historical_district:str|None=None; current_administrative_context:list[str]=[]; matched_geographic_context:str|None=None; administrative_context_agreement:bool|None=None; provider_ref_id:str|None=None; source:str; source_version:str; verification_status:str; latitude:float|None=None; longitude:float|None=None; ranking_score:float; name_similarity:float; accented_similarity:float; folded_similarity:float; district_agreement:bool|None=None; score_explanation:list[str]=[]; match_type:str
class ResolveResponse(BaseModel):
    status:str; lookup_strategy:str="ADMINISTRATIVE_LOOKUP"; era_detected:str="UNKNOWN"; street_resolution_state:str|None=None; confirmation_state:str|None=None; input_type:str="STREET_ADDRESS"; building_code:str|None=None; parsed:dict[str,Any]={}; successors:list[dict[str,Any]]=[]; branches:list[dict[str,Any]]=[]; display:dict[str,Any]={}; street_candidates:list[StreetCandidate]=[]; search_evidence:list[dict[str,Any]]=[]; primary_result:dict[str,Any]|None=None; alternative_results:list[dict[str,Any]]=[]; provider_selection:dict[str,Any]|None=None; provider_conflicts:list[dict[str,Any]]=[]; resolved_locations:list[dict[str,Any]]=[]; clarification_options:list[str]=[]; house_level_verified:bool=False; notes:list[str]=[]; rag:dict[str,Any]={}; parsed_address:dict[str,Any]; historical_administrative_unit:dict[str,Any]|None; historical_administrative_candidates:list[dict[str,Any]]=[]; current_administrative_candidates:list[Candidate]; source_evidence:list[dict[str,str]]; provider_results:dict[str,Any]={}; verification_states:dict[str,Any]; next_action:dict[str,str]|None; clarification_question:str|None; coordinates:None=None; geographic_candidates:list[GeocodedCandidate]=[]
