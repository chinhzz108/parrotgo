from src.services.addressbridge import resolve_hanoi_address


def test_service_facade_returns_post_merger_candidate_with_pair_evidence():
    result = resolve_hanoi_address("Số 1 Trúc Bạch, Ba Đình, Hà Nội")

    assert result["status"] == "RESOLVED_FULL_TRANSFER"
    assert result["successors"][0]["new_code"] == "00004"
    assert result["successors"][0]["from"][0]["clauses"] == ["Điều 1, khoản 3"]
    assert result["house_level_verified"] is False


def test_service_facade_preserves_partial_transfer_ambiguity():
    result = resolve_hanoi_address("22 phố Báo Khánh, Hàng Trống, Hoàn Kiếm, Hà Nội")

    assert [item["new_code"] for item in result["successors"]] == ["00070", "00082"]
    assert result["coordinates"] is None
    assert result["house_level_verified"] is False
