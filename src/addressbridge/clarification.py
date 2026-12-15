def question(parsed,candidate_count):
    if candidate_count>1:
        if not parsed.get("street_name"): return "Bác cho cháu xin tên phố nhé."
        if not parsed.get("house_number"): return "Bác cho cháu xin thêm số nhà nhé."
        if not parsed.get("alley_number"): return "Bác cho cháu xin thêm số ngõ nhé."
        if not parsed.get("sub_alley_number"): return "Bác cho cháu xin thêm số ngách nhé."
        return "Bác cho cháu xin thêm mốc địa điểm gần nhất nhé."
    return "Bác cho cháu xin thêm số nhà và tên phố nhé."
