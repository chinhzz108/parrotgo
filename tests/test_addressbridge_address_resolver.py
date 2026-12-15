from src.addressbridge.resolver import resolve
from src.addressbridge.parser import parse_address
def test_hang_bong_returns_both_successors_without_unique_selection():
    r=resolve("Phường Hàng Bông, Hoàn Kiếm cũ, Hà Nội")
    assert r["status"] in {"NEEDS_CLARIFICATION", "CANDIDATES_PARTIAL"}
    assert {x["current_unit_code"] for x in r["current_administrative_candidates"]}=={"00070","00082"}
    assert r["coordinates"] is None and all(x["location_verification_status"]=="LOCATION_RESOLUTION_UNVERIFIED" for x in r["current_administrative_candidates"])
def test_old_unit_identification_with_house_and_street():
    r=resolve("12 Phố Hàng Bạc, phường Hàng Bạc, quận Hoàn Kiếm, Hà Nội")
    assert r["historical_administrative_unit"]["official_code"]=="00061"
    assert r["status"] in {"CANDIDATES_FOUND","NEEDS_CLARIFICATION","RESOLVED_FULL_TRANSFER"}
def test_unknown_does_not_fabricate():
    r=resolve("99 đường Không Tồn Tại, phường Không Có, Hà Nội")
    assert r["status"] in {"NOT_FOUND","NEEDS_CLARIFICATION"} and r["coordinates"] is None

def test_parser_extracts_house_alley_and_street():
    p=parse_address("Số 12 ngõ 34 phố Kim Mã, phường Kim Mã, quận Ba Đình cũ, Hà Nội")
    assert (p.house_number,p.alley_number,p.street_name)==("12","34","Kim Mã")

def test_parser_extracts_sub_alley():
    p=parse_address("Số 12 ngõ 34 ngách 5 đường Kim Mã, phường Kim Mã, quận Ba Đình cũ, Hà Nội")
    assert (p.house_number,p.alley_number,p.sub_alley_number,p.street_name)==("12","34","5","Kim Mã")

def test_parser_extracts_street_and_road_prefixes():
    assert parse_address("12 phố Kim Mã, phường Kim Mã, Hà Nội").street_name=="Kim Mã"
    assert parse_address("12 đường Kim Mã, phường Kim Mã, Hà Nội").street_name=="Kim Mã"

def test_clarification_does_not_repeat_known_address_components():
    r=resolve("Số 12 ngõ 34 phố Kim Mã, phường Kim Mã, quận Ba Đình cũ, Hà Nội")
    assert "số ngõ" not in (r["clarification_question"] or "")
    assert "số nhà" not in (r["clarification_question"] or "")
