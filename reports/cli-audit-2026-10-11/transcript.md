# Nhật ký kiểm thử CLI live

Thời gian xử lý đã trừ thời gian chờ chủ động giữa request. “Không lỗi NLU” không có nghĩa địa chỉ/booking đúng.

## address_house — lượt 1

Khách: Đón tôi tại 12 Cầu Giấy, Hà Nội

Bot: Dạ một là Phường Nghĩa Đô; hai là Phường Yên Hòa. Cả hai đều ở Thành phố Hà Nội. Mình chọn địa điểm một hay hai ạ?

Xử lý: 3.550s; chờ hạn mức: 0.000s; NLU error: None; trạng thái: collecting; bookings: 0

```json
{
  "slots": {
    "pickup": {
      "address_name": null,
      "requested_name": null,
      "input_level": "place",
      "coords_purpose": "service_area_reference",
      "service_area_allowed": false,
      "needs_pickup_detail": false,
      "customer_composed": false,
      "raw": "12 Cầu Giấy, Hà Nội",
      "formatted": null,
      "coords": null,
      "components": {},
      "note": null,
      "place_id": null,
      "gate_id": null,
      "location_precision": "unknown",
      "is_mega_poi": false,
      "default_point_used": false,
      "gate_resolved": false,
      "requires_confirmation": false,
      "clarification_kind": "ab",
      "candidates": [
        {
          "ref_id": "auto:RAkPZCIwcQgcUwNTBxZkXfPTzNn8WAUNf1cN9s9URvT1-4JZCVYEHVNRAQcZXgBbAB0EBQVVFVlQBlcDBglcBFMAXwRXCAZSAlMOdQIORlcWXQ",
          "name": "Phường Nghĩa Đô",
          "formatted": "Phường Nghĩa Đô, Thành phố Hà Nội",
          "components": {
            "detail": null,
            "street": null,
            "ward": "Phường Nghĩa Đô",
            "province_city": "Thành phố Hà Nội",
            "district": null
          },
          "city": "Thành phố Hà Nội",
          "entry_points": [],
          "distance": 4.224499920776907,
          "source": "vietmap_v4"
        },
        {
          "ref_id": "auto:RAkPZCIwcQgfUgJVBxZkXfPTzNn8WAUNaPPPXEZ9pYIEAw1QA0oFAVFbBgUVUwRSAh0EAABYHFJUGFUUCQBSB1UBUgBVCAZWCSJUXxAHDgk",
          "name": "Phường Yên Hòa",
          "formatted": "Phường Yên Hòa, Thành phố Hà Nội",
          "components": {
            "detail": null,
            "street": null,
            "ward": "Phường Yên Hòa",
            "province_city": "Thành phố Hà Nội",
            "district": null
          },
          "city": "Thành phố Hà Nội",
          "entry_points": [],
          "distance": 4.669199468703187,
          "source": "vietmap_v4"
        }
      ],
      "status": "needs_clarification"
    },
    "destination": {
      "address_name": null,
      "requested_name": null,
      "input_level": "place",
      "coords_purpose": "service_area_reference",
      "service_area_allowed": false,
      "needs_pickup_detail": false,
      "customer_composed": false,
      "raw": null,
      "formatted": null,
      "coords": null,
      "components": {},
      "note": null,
      "place_id": null,
      "gate_id": null,
      "location_precision": "unknown",
      "is_mega_poi": false,
      "default_point_used": false,
      "gate_resolved": false,
      "requires_confirmation": false,
      "clarification_kind": null,
      "candidates": [],
      "status": "empty"
    },
    "pickup_time": {
      "value": "now",
      "raw": null,
      "anchored_at": null,
      "status": "extracted"
    },
    "vehicle_type": {
      "value": null,
      "status": "empty"
    },
    "stopovers": [],
    "passengers": {
      "value": null,
      "status": "empty"
    },
    "general_note": null,
    "distance_km": null,
    "duration_minutes": null
  },
  "action": {
    "action_type": "clarify_address",
    "target_slots": [
      "pickup"
    ],
    "metadata": {
      "type": "ab"
    }
  },
  "qa": null,
  "extracted": [
    {
      "slot_name": "pickup",
      "value": "12 Cầu Giấy, Hà Nội",
      "source_text": "12 Cầu Giấy, Hà Nội",
      "metadata": {
        "operation": "replace",
        "raw_full": "12 Cầu Giấy, Hà Nội"
      }
    }
  ]
}
```

## address_alley — lượt 1

Khách: Đón tôi tại số 8 ngách 12 ngõ 68 Cầu Giấy, Hà Nội

Bot: Dạ một là 68 Cầu Giấy; hai là Công Ty Diệt Mối Khử Trùng Xuyên Việt 68 Cầu Giấy. Cả hai đều ở Phường Nghĩa Đô, Thành phố Hà Nội. Mình chọn địa điểm một hay hai ạ?

Xử lý: 1.205s; chờ hạn mức: 8.937s; NLU error: None; trạng thái: collecting; bookings: 0

```json
{
  "slots": {
    "pickup": {
      "address_name": null,
      "requested_name": null,
      "input_level": "place",
      "coords_purpose": "service_area_reference",
      "service_area_allowed": false,
      "needs_pickup_detail": false,
      "customer_composed": false,
      "raw": "số 8 ngách 12 ngõ 68 Cầu Giấy, Hà Nội",
      "formatted": null,
      "coords": null,
      "components": {},
      "note": null,
      "place_id": null,
      "gate_id": null,
      "location_precision": "unknown",
      "is_mega_poi": false,
      "default_point_used": false,
      "gate_resolved": false,
      "requires_confirmation": false,
      "clarification_kind": "ab",
      "candidates": [
        {
          "ref_id": "auto:RAkPcicmZ3d-NQghdh5xAwQiHFsnBlcfAHJRCVANRnOEgpEXEiNc0tnHTAkWVANMAh4FBAVUHFFWBlIdAQVeA1YASAhVCANWBFIDA1NSBQIaXXQDXl5RDgNbFiGAjMVYEXcM09yQHw",
          "name": "68 Cầu Giấy",
          "formatted": "68 Cầu Giấy, Phường Nghĩa Đô, Thành phố Hà Nội",
          "components": {
            "detail": null,
            "street": null,
            "ward": "Phường Nghĩa Đô",
            "province_city": "Thành phố Hà Nội",
            "district": null
          },
          "city": "Thành phố Hà Nội",
          "entry_points": [],
          "distance": 4.1707477360136895,
          "source": "vietmap_v4"
        },
        {
          "ref_id": "auto:RAkPYywrDwtpXgVadml1dwxaGSEgdycWcvPRXAEVMklFfF-DieNBEy6DjqNERnkK05aZFWER7tsPUUJ1REmmmAgVMFmEg7EWCVINEyCDj5VYRnUL05eRTA5RHExRBVMcAQdUAVEFVgBVDQ1TAlEbC1NSAAYbUAdbAh0EBQ1YawMNRQcWBwhecYePwUVFf1-DiMFM",
          "name": "Công Ty Diệt Mối Khử Trùng Xuyên Việt",
          "formatted": "Công Ty Diệt Mối Khử Trùng Xuyên Việt 68 Cầu Giấy, Phường Nghĩa Đô, Thành phố Hà Nội",
          "components": {
            "detail": null,
            "street": null,
            "ward": "Phường Nghĩa Đô",
            "province_city": "Thành phố Hà Nội",
            "district": null
          },
          "city": "Thành phố Hà Nội",
          "entry_points": [],
          "distance": 4.170747845871573,
          "source": "vietmap_v4"
        }
      ],
      "status": "needs_clarification"
    },
    "destination": {
      "address_name": null,
      "requested_name": null,
      "input_level": "place",
      "coords_purpose": "service_area_reference",
      "service_area_allowed": false,
      "needs_pickup_detail": false,
      "customer_composed": false,
      "raw": null,
      "formatted": null,
      "coords": null,
      "components": {},
      "note": null,
      "place_id": null,
      "gate_id": null,
      "location_precision": "unknown",
      "is_mega_poi": false,
      "default_point_used": false,
      "gate_resolved": false,
      "requires_confirmation": false,
      "clarification_kind": null,
      "candidates": [],
      "status": "empty"
    },
    "pickup_time": {
      "value": "now",
      "raw": null,
      "anchored_at": null,
      "status": "extracted"
    },
    "vehicle_type": {
      "value": null,
      "status": "empty"
    },
    "stopovers": [],
    "passengers": {
      "value": null,
      "status": "empty"
    },
    "general_note": null,
    "distance_km": null,
    "duration_minutes": null
  },
  "action": {
    "action_type": "clarify_address",
    "target_slots": [
      "pickup"
    ],
    "metadata": {
      "type": "ab"
    }
  },
  "qa": null,
  "extracted": [
    {
      "slot_name": "pickup",
      "value": "số 8 ngách 12 ngõ 68 Cầu Giấy, Hà Nội",
      "source_text": "số 8 ngách 12 ngõ 68 Cầu Giấy, Hà Nội",
      "metadata": {
        "operation": "replace",
        "raw_full": "số 8 ngách 12 ngõ 68 Cầu Giấy, Hà Nội"
      }
    }
  ]
}
```

## address_fraction — lượt 1

Khách: Đón tôi tại 12/3A Nguyễn Trãi, Hà Nội

Bot: Dạ một là Xã Thượng Phúc; hai là Phường Hà Đông. Cả hai đều ở Thành phố Hà Nội. Mình chọn địa điểm một hay hai ạ?

Xử lý: 1.167s; chờ hạn mức: 8.786s; NLU error: None; trạng thái: collecting; bookings: 0

```json
{
  "slots": {
    "pickup": {
      "address_name": null,
      "requested_name": null,
      "input_level": "place",
      "coords_purpose": "service_area_reference",
      "service_area_allowed": false,
      "needs_pickup_detail": false,
      "customer_composed": false,
      "raw": "12/3A Nguyễn Trãi, Hà Nội",
      "formatted": null,
      "coords": null,
      "components": {},
      "note": null,
      "place_id": null,
      "gate_id": null,
      "location_precision": "unknown",
      "is_mega_poi": false,
      "default_point_used": false,
      "gate_resolved": false,
      "requires_confirmation": false,
      "clarification_kind": "ab",
      "candidates": [
        {
          "ref_id": "auto:RAkPZCIwcQgfVABaARZs9pZDeQqnhoOWkl4CEjZdpYoGAw1QAkoNB1FbBgQcXgNSAh0EBwJYHFJUGFoYAgRRAVYAVwBVCAZUCSJUXxAHDgk",
          "name": "Xã Thượng Phúc",
          "formatted": "Xã Thượng Phúc, Thành phố Hà Nội",
          "components": {
            "detail": null,
            "street": null,
            "ward": "Xã Thượng Phúc",
            "province_city": "Thành phố Hà Nội",
            "district": null
          },
          "city": "Thành phố Hà Nội",
          "entry_points": [],
          "distance": 21.706610323965393,
          "source": "vietmap_v4"
        },
        {
          "ref_id": "auto:RAkPZCIwcQgfVwVVAxZkXfPTzNn8WAUNefPFEqKlpYQLXw1ZAFQbClVaAAsZXgFQAh0EBQNWFlNRA0waBgJSBlQFXgFVCAZSB19zUg8RUAkW",
          "name": "Phường Hà Đông",
          "formatted": "Phường Hà Đông, Thành phố Hà Nội",
          "components": {
            "detail": null,
            "street": null,
            "ward": "Phường Hà Đông",
            "province_city": "Thành phố Hà Nội",
            "district": null
          },
          "city": "Thành phố Hà Nội",
          "entry_points": [],
          "distance": 10.506698050539633,
          "source": "vietmap_v4"
        }
      ],
      "status": "needs_clarification"
    },
    "destination": {
      "address_name": null,
      "requested_name": null,
      "input_level": "place",
      "coords_purpose": "service_area_reference",
      "service_area_allowed": false,
      "needs_pickup_detail": false,
      "customer_composed": false,
      "raw": null,
      "formatted": null,
      "coords": null,
      "components": {},
      "note": null,
      "place_id": null,
      "gate_id": null,
      "location_precision": "unknown",
      "is_mega_poi": false,
      "default_point_used": false,
      "gate_resolved": false,
      "requires_confirmation": false,
      "clarification_kind": null,
      "candidates": [],
      "status": "empty"
    },
    "pickup_time": {
      "value": "now",
      "raw": null,
      "anchored_at": null,
      "status": "extracted"
    },
    "vehicle_type": {
      "value": null,
      "status": "empty"
    },
    "stopovers": [],
    "passengers": {
      "value": null,
      "status": "empty"
    },
    "general_note": null,
    "distance_km": null,
    "duration_minutes": null
  },
  "action": {
    "action_type": "clarify_address",
    "target_slots": [
      "pickup"
    ],
    "metadata": {
      "type": "ab"
    }
  },
  "qa": null,
  "extracted": [
    {
      "slot_name": "pickup",
      "value": "12/3A Nguyễn Trãi, Hà Nội",
      "source_text": "12/3A Nguyễn Trãi, Hà Nội",
      "metadata": {
        "operation": "replace",
        "raw_full": "12/3A Nguyễn Trãi, Hà Nội"
      }
    }
  ]
}
```

## address_old_admin — lượt 1

Khách: Đón tôi tại 15 Tràng Tiền, quận Hoàn Kiếm, Hà Nội

Bot: Dạ một là Phường Hoàn Kiếm; hai là Phường Cửa Nam. Cả hai đều ở Thành phố Hà Nội. Mình chọn địa điểm một hay hai ạ?

Xử lý: 1.085s; chờ hạn mức: 8.817s; NLU error: None; trạng thái: collecting; bookings: 0

```json
{
  "slots": {
    "pickup": {
      "address_name": null,
      "requested_name": null,
      "input_level": "place",
      "coords_purpose": "service_area_reference",
      "service_area_allowed": false,
      "needs_pickup_detail": false,
      "customer_composed": false,
      "raw": "15 Tràng Tiền, quận Hoàn Kiếm, Hà Nội",
      "formatted": null,
      "coords": null,
      "components": {},
      "note": null,
      "place_id": null,
      "gate_id": null,
      "location_precision": "unknown",
      "is_mega_poi": false,
      "default_point_used": false,
      "gate_resolved": false,
      "requires_confirmation": false,
      "clarification_kind": "ab",
      "candidates": [
        {
          "ref_id": "auto:RAkPZCIwcQgeVwVXBxZkXfPTzNn8WAUNeV-mkggVLVmEgokPCV8HAk1SBwcfUQpRCxUEBQVTGllQBlcDCQVSBVQGXwNWCAZSAlEOdQIORlcWXQ",
          "name": "Phường Hoàn Kiếm",
          "formatted": "Phường Hoàn Kiếm, Thành phố Hà Nội",
          "components": {
            "detail": null,
            "street": null,
            "ward": "Phường Hoàn Kiếm",
            "province_city": "Thành phố Hà Nội",
            "district": null
          },
          "city": "Thành phố Hà Nội",
          "entry_points": [],
          "distance": 2.6152536761325287,
          "source": "vietmap_v4"
        },
        {
          "ref_id": "auto:RAkPZCIwcQgcUQZTCxZkXfPTzNn8WAUNctHenwcVKFEIAw1QA0oFAVVQAQofUgZSAh0EAQFYHFJUGFoZAgVdBV8NXwBVCAZVCSJUXxAHDgk",
          "name": "Phường Cửa Nam",
          "formatted": "Phường Cửa Nam, Thành phố Hà Nội",
          "components": {
            "detail": null,
            "street": null,
            "ward": "Phường Cửa Nam",
            "province_city": "Thành phố Hà Nội",
            "district": null
          },
          "city": "Thành phố Hà Nội",
          "entry_points": [],
          "distance": 1.3972037896976552,
          "source": "vietmap_v4"
        }
      ],
      "status": "needs_clarification"
    },
    "destination": {
      "address_name": null,
      "requested_name": null,
      "input_level": "place",
      "coords_purpose": "service_area_reference",
      "service_area_allowed": false,
      "needs_pickup_detail": false,
      "customer_composed": false,
      "raw": null,
      "formatted": null,
      "coords": null,
      "components": {},
      "note": null,
      "place_id": null,
      "gate_id": null,
      "location_precision": "unknown",
      "is_mega_poi": false,
      "default_point_used": false,
      "gate_resolved": false,
      "requires_confirmation": false,
      "clarification_kind": null,
      "candidates": [],
      "status": "empty"
    },
    "pickup_time": {
      "value": "now",
      "raw": null,
      "anchored_at": null,
      "status": "extracted"
    },
    "vehicle_type": {
      "value": null,
      "status": "empty"
    },
    "stopovers": [],
    "passengers": {
      "value": null,
      "status": "empty"
    },
    "general_note": null,
    "distance_km": null,
    "duration_minutes": null
  },
  "action": {
    "action_type": "clarify_address",
    "target_slots": [
      "pickup"
    ],
    "metadata": {
      "type": "ab"
    }
  },
  "qa": null,
  "extracted": [
    {
      "slot_name": "pickup",
      "value": "15 Tràng Tiền, quận Hoàn Kiếm, Hà Nội",
      "source_text": "15 Tràng Tiền, quận Hoàn Kiếm, Hà Nội",
      "metadata": {
        "operation": "replace",
        "raw_full": "15 Tràng Tiền, quận Hoàn Kiếm, Hà Nội"
      }
    }
  ]
}
```

## address_new_admin — lượt 1

Khách: Đón tôi tại 15 Tràng Tiền, phường Hoàn Kiếm, Hà Nội

Bot: Dạ một là Phố Tràng Tiền; hai là Sảnh Chính Tòa Nhà International Center Phố Tràng Tiền. Cả hai đều ở Phường Hoàn Kiếm, Thành phố Hà Nội. Mình chọn địa điểm một hay hai ạ?

Xử lý: 1.128s; chờ hạn mức: 8.914s; NLU error: None; trạng thái: collecting; bookings: 0

```json
{
  "slots": {
    "pickup": {
      "address_name": null,
      "requested_name": null,
      "input_level": "place",
      "coords_purpose": "service_area_reference",
      "service_area_allowed": false,
      "needs_pickup_detail": false,
      "customer_composed": false,
      "raw": "15 Tràng Tiền, phường Hoàn Kiếm, Hà Nội",
      "formatted": null,
      "coords": null,
      "components": {},
      "note": null,
      "place_id": null,
      "gate_id": null,
      "location_precision": "unknown",
      "is_mega_poi": false,
      "default_point_used": false,
      "gate_resolved": false,
      "requires_confirmation": false,
      "clarification_kind": "ab",
      "candidates": [
        {
          "ref_id": "auto:RAkPYDcwcHd5XFdQAUsCUA1STABTB1EdVFZVC1cEVVJdClcDVFZTAlpSBwIfAAEBABUHDVEFGQFYV1cfBgkHUF8EBAQHWVJWV1wOYwuDjqMNMkChkkNTFWEKzNngWFkWAwFLAlQBUQVXDA9bC1YCC1RZBAIYSApXCh4BBwBTHVpWBVcbCnYEXhVQXQs",
          "name": "Phố Tràng Tiền",
          "formatted": "Phố Tràng Tiền, Phường Hoàn Kiếm, Thành phố Hà Nội",
          "components": {
            "detail": null,
            "street": null,
            "ward": "Phường Hoàn Kiếm",
            "province_city": "Thành phố Hà Nội",
            "district": null
          },
          "city": "Thành phố Hà Nội",
          "entry_points": [],
          "distance": 2.7053388361080053,
          "source": "vietmap_v4"
        },
        {
          "ref_id": "auto:RAkPdi02Z2tyNn0rfHkOAgJUHCdWdVQVAglUC1IFUAs22YzBXAwVcAuhmFxFRmahgEwUe12gjUIoWBZIQ14ERg9aCFEJGHUHXBBQQUMyXdOW9xI2QO6UW1JDeQuAjeNDCgtXA0gFVARdAQ5RB1AFA1NSAgAWVwJXHBUBAAFSHldSDlIdAQBQCSBUCkMAAw0yWoWOokM2R_GNCFVCZkTVjrQN",
          "name": "Sảnh Chính Tòa Nhà International Center Phố Tràng Tiền",
          "formatted": "Sảnh Chính Tòa Nhà International Center Phố Tràng Tiền, Phường Hoàn Kiếm, Thành phố Hà Nội",
          "components": {
            "detail": null,
            "street": null,
            "ward": "Phường Hoàn Kiếm",
            "province_city": "Thành phố Hà Nội",
            "district": null
          },
          "city": "Thành phố Hà Nội",
          "entry_points": [],
          "distance": 2.4210234803976323,
          "source": "vietmap_v4"
        }
      ],
      "status": "needs_clarification"
    },
    "destination": {
      "address_name": null,
      "requested_name": null,
      "input_level": "place",
      "coords_purpose": "service_area_reference",
      "service_area_allowed": false,
      "needs_pickup_detail": false,
      "customer_composed": false,
      "raw": null,
      "formatted": null,
      "coords": null,
      "components": {},
      "note": null,
      "place_id": null,
      "gate_id": null,
      "location_precision": "unknown",
      "is_mega_poi": false,
      "default_point_used": false,
      "gate_resolved": false,
      "requires_confirmation": false,
      "clarification_kind": null,
      "candidates": [],
      "status": "empty"
    },
    "pickup_time": {
      "value": "now",
      "raw": null,
      "anchored_at": null,
      "status": "extracted"
    },
    "vehicle_type": {
      "value": null,
      "status": "empty"
    },
    "stopovers": [],
    "passengers": {
      "value": null,
      "status": "empty"
    },
    "general_note": null,
    "distance_km": null,
    "duration_minutes": null
  },
  "action": {
    "action_type": "clarify_address",
    "target_slots": [
      "pickup"
    ],
    "metadata": {
      "type": "ab"
    }
  },
  "qa": null,
  "extracted": [
    {
      "slot_name": "pickup",
      "value": "15 Tràng Tiền, phường Hoàn Kiếm, Hà Nội",
      "source_text": "15 Tràng Tiền, phường Hoàn Kiếm, Hà Nội",
      "metadata": {
        "operation": "replace",
        "raw_full": "15 Tràng Tiền, phường Hoàn Kiếm, Hà Nội"
      }
    }
  ]
}
```

## address_no_accents — lượt 1

Khách: Đón tôi tại 12 Cau Giay Ha Noi

Bot: Dạ một là Phường Nghĩa Đô; hai là Phường Yên Hòa. Cả hai đều ở Thành phố Hà Nội. Mình chọn địa điểm một hay hai ạ?

Xử lý: 1.395s; chờ hạn mức: 8.857s; NLU error: None; trạng thái: collecting; bookings: 0

```json
{
  "slots": {
    "pickup": {
      "address_name": null,
      "requested_name": null,
      "input_level": "place",
      "coords_purpose": "service_area_reference",
      "service_area_allowed": false,
      "needs_pickup_detail": false,
      "customer_composed": false,
      "raw": "12 Cau Giay Ha Noi",
      "formatted": null,
      "coords": null,
      "components": {},
      "note": null,
      "place_id": null,
      "gate_id": null,
      "location_precision": "unknown",
      "is_mega_poi": false,
      "default_point_used": false,
      "gate_resolved": false,
      "requires_confirmation": false,
      "clarification_kind": "ab",
      "candidates": [
        {
          "ref_id": "auto:RAkPZCIwcQgcUwNTBxZkXfPTzNn8WAUNf1cN9s9URvT1-4JZCVYEHVNRAQcZXgBbAB0EBQVVFVlQBlcDBglcBFMAXwRXCAZSAlMOdQIORlcWXQ",
          "name": "Phường Nghĩa Đô",
          "formatted": "Phường Nghĩa Đô, Thành phố Hà Nội",
          "components": {
            "detail": null,
            "street": null,
            "ward": "Phường Nghĩa Đô",
            "province_city": "Thành phố Hà Nội",
            "district": null
          },
          "city": "Thành phố Hà Nội",
          "entry_points": [],
          "distance": 4.224499920776907,
          "source": "vietmap_v4"
        },
        {
          "ref_id": "auto:RAkPZCIwcQgfUgJVBxZkXfPTzNn8WAUNaPPPXEZ9pYIEAw1QA0oFAVFbBgUVUwRSAh0EAABYHFJUGFUUCQBSB1UBUgBVCAZWCSJUXxAHDgk",
          "name": "Phường Yên Hòa",
          "formatted": "Phường Yên Hòa, Thành phố Hà Nội",
          "components": {
            "detail": null,
            "street": null,
            "ward": "Phường Yên Hòa",
            "province_city": "Thành phố Hà Nội",
            "district": null
          },
          "city": "Thành phố Hà Nội",
          "entry_points": [],
          "distance": 4.669199468703187,
          "source": "vietmap_v4"
        }
      ],
      "status": "needs_clarification"
    },
    "destination": {
      "address_name": null,
      "requested_name": null,
      "input_level": "place",
      "coords_purpose": "service_area_reference",
      "service_area_allowed": false,
      "needs_pickup_detail": false,
      "customer_composed": false,
      "raw": null,
      "formatted": null,
      "coords": null,
      "components": {},
      "note": null,
      "place_id": null,
      "gate_id": null,
      "location_precision": "unknown",
      "is_mega_poi": false,
      "default_point_used": false,
      "gate_resolved": false,
      "requires_confirmation": false,
      "clarification_kind": null,
      "candidates": [],
      "status": "empty"
    },
    "pickup_time": {
      "value": "now",
      "raw": null,
      "anchored_at": null,
      "status": "extracted"
    },
    "vehicle_type": {
      "value": null,
      "status": "empty"
    },
    "stopovers": [],
    "passengers": {
      "value": null,
      "status": "empty"
    },
    "general_note": null,
    "distance_km": null,
    "duration_minutes": null
  },
  "action": {
    "action_type": "clarify_address",
    "target_slots": [
      "pickup"
    ],
    "metadata": {
      "type": "ab"
    }
  },
  "qa": null,
  "extracted": [
    {
      "slot_name": "pickup",
      "value": "12 Cau Giay Ha Noi",
      "source_text": "12 Cau Giay Ha Noi",
      "metadata": {
        "operation": "replace",
        "raw_full": "12 Cau Giay Ha Noi"
      }
    }
  ]
}
```

## address_typo — lượt 1

Khách: Đón tôi tại 12 Cầu Giấyy, Hà Nọi

Bot: Dạ một là Đồ Câu Gia Bảo, Phường Yên Nghĩa; hai là Công Ty Trách Nhiệm Hữu Hạn Toàn Cầu Gia Bảo, Phường Khương Đình. Cả hai đều ở Thành phố Hà Nội. Mình chọn địa điểm một hay hai ạ?

Xử lý: 1.351s; chờ hạn mức: 8.598s; NLU error: None; trạng thái: collecting; bookings: 0

```json
{
  "slots": {
    "pickup": {
      "address_name": null,
      "requested_name": null,
      "input_level": "place",
      "coords_purpose": "service_area_reference",
      "service_area_allowed": false,
      "needs_pickup_detail": false,
      "customer_composed": false,
      "raw": "12 Cầu Giấyy, Hà Nọi",
      "formatted": null,
      "coords": null,
      "components": {},
      "note": null,
      "place_id": null,
      "gate_id": null,
      "location_precision": "unknown",
      "is_mega_poi": false,
      "default_point_used": false,
      "gate_resolved": false,
      "requires_confirmation": false,
      "clarification_kind": "ab",
      "candidates": [
        {
          "ref_id": "auto:RAkPYywrDwIdInEhdh4CAHBVGVVScFEW9aCEifUVJfPHTRYlWwUVcYLYll0WXQBSHBQBAwFXHVNVB1IdAQBWCVcFUx5SCg9QBFMAClRSBQIdUwkkU0FHUA5Y",
          "name": "Đồ Câu Gia Bảo",
          "formatted": "Đồ Câu Gia Bảo, Phường Yên Nghĩa, Thành phố Hà Nội",
          "components": {
            "detail": null,
            "street": null,
            "ward": "Phường Yên Nghĩa",
            "province_city": "Thành phố Hà Nội",
            "district": null
          },
          "city": "Thành phố Hà Nội",
          "entry_points": [],
          "distance": 15.03855599635727,
          "source": "vietmap_v4"
        },
        {
          "ref_id": "auto:RAlSCTMtfAgcMgsyBRltb3YxYTggYzppCnOmhghSRmQcGGIQ8cVWW0MsXVvM3bUPEmXVjpoWDSqAjMNDEWQK8cZbRnOEgpEXEiNcUkMg1IiOCQlZAB0aDA1XHVVRAlIVAQZdBV0EVgVLAAdXBFMBClVSAwMeXXQDXl5RDg4",
          "name": "Công Ty Trách Nhiệm Hữu Hạn Toàn Cầu Gia Bảo",
          "formatted": "Công Ty Trách Nhiệm Hữu Hạn Toàn Cầu Gia Bảo, Phường Khương Đình, Thành phố Hà Nội",
          "components": {
            "detail": null,
            "street": null,
            "ward": "Phường Khương Đình",
            "province_city": "Thành phố Hà Nội",
            "district": null
          },
          "city": "Thành phố Hà Nội",
          "entry_points": [],
          "distance": 6.397859437614655,
          "source": "vietmap_v4"
        }
      ],
      "status": "needs_clarification"
    },
    "destination": {
      "address_name": null,
      "requested_name": null,
      "input_level": "place",
      "coords_purpose": "service_area_reference",
      "service_area_allowed": false,
      "needs_pickup_detail": false,
      "customer_composed": false,
      "raw": null,
      "formatted": null,
      "coords": null,
      "components": {},
      "note": null,
      "place_id": null,
      "gate_id": null,
      "location_precision": "unknown",
      "is_mega_poi": false,
      "default_point_used": false,
      "gate_resolved": false,
      "requires_confirmation": false,
      "clarification_kind": null,
      "candidates": [],
      "status": "empty"
    },
    "pickup_time": {
      "value": "now",
      "raw": null,
      "anchored_at": null,
      "status": "extracted"
    },
    "vehicle_type": {
      "value": null,
      "status": "empty"
    },
    "stopovers": [],
    "passengers": {
      "value": null,
      "status": "empty"
    },
    "general_note": null,
    "distance_km": null,
    "duration_minutes": null
  },
  "action": {
    "action_type": "clarify_address",
    "target_slots": [
      "pickup"
    ],
    "metadata": {
      "type": "ab"
    }
  },
  "qa": null,
  "extracted": [
    {
      "slot_name": "pickup",
      "value": "12 Cầu Giấy, Hà Nội",
      "source_text": "12 Cầu Giấyy, Hà Nọi",
      "metadata": {
        "operation": "replace",
        "raw_full": "12 Cầu Giấyy, Hà Nọi"
      }
    }
  ]
}
```

## address_street_only — lượt 1

Khách: Đón tôi tại Nguyễn Trãi, Hà Nội

Bot: Dạ một là Xã Thượng Phúc; hai là Phường Hà Đông. Cả hai đều ở Thành phố Hà Nội. Mình chọn địa điểm một hay hai ạ?

Xử lý: 1.403s; chờ hạn mức: 8.639s; NLU error: None; trạng thái: collecting; bookings: 0

```json
{
  "slots": {
    "pickup": {
      "address_name": null,
      "requested_name": null,
      "input_level": "place",
      "coords_purpose": "service_area_reference",
      "service_area_allowed": false,
      "needs_pickup_detail": false,
      "customer_composed": false,
      "raw": "Nguyễn Trãi, Hà Nội",
      "formatted": null,
      "coords": null,
      "components": {},
      "note": null,
      "place_id": null,
      "gate_id": null,
      "location_precision": "unknown",
      "is_mega_poi": false,
      "default_point_used": false,
      "gate_resolved": false,
      "requires_confirmation": false,
      "clarification_kind": "ab",
      "candidates": [
        {
          "ref_id": "auto:RAkPZCIwcQgfVABaARZs9pZDeQqnhoOWkl4CEjZdpYoGAw1QAkoNB1FbBgQcXgNSAh0EBwJYHFJUGFoYAgRRAVYAVwBVCAZUCSJUXxAHDgk",
          "name": "Xã Thượng Phúc",
          "formatted": "Xã Thượng Phúc, Thành phố Hà Nội",
          "components": {
            "detail": null,
            "street": null,
            "ward": "Xã Thượng Phúc",
            "province_city": "Thành phố Hà Nội",
            "district": null
          },
          "city": "Thành phố Hà Nội",
          "entry_points": [],
          "distance": 21.706610323965393,
          "source": "vietmap_v4"
        },
        {
          "ref_id": "auto:RAkPZCIwcQgfVwVVAxZkXfPTzNn8WAUNefPFEqKlpYQLXw1ZAFQbClVaAAsZXgFQAh0EBQNWFlNRA0waBgJSBlQFXgFVCAZSB19zUg8RUAkW",
          "name": "Phường Hà Đông",
          "formatted": "Phường Hà Đông, Thành phố Hà Nội",
          "components": {
            "detail": null,
            "street": null,
            "ward": "Phường Hà Đông",
            "province_city": "Thành phố Hà Nội",
            "district": null
          },
          "city": "Thành phố Hà Nội",
          "entry_points": [],
          "distance": 10.506698050539633,
          "source": "vietmap_v4"
        }
      ],
      "status": "needs_clarification"
    },
    "destination": {
      "address_name": null,
      "requested_name": null,
      "input_level": "place",
      "coords_purpose": "service_area_reference",
      "service_area_allowed": false,
      "needs_pickup_detail": false,
      "customer_composed": false,
      "raw": null,
      "formatted": null,
      "coords": null,
      "components": {},
      "note": null,
      "place_id": null,
      "gate_id": null,
      "location_precision": "unknown",
      "is_mega_poi": false,
      "default_point_used": false,
      "gate_resolved": false,
      "requires_confirmation": false,
      "clarification_kind": null,
      "candidates": [],
      "status": "empty"
    },
    "pickup_time": {
      "value": "now",
      "raw": null,
      "anchored_at": null,
      "status": "extracted"
    },
    "vehicle_type": {
      "value": null,
      "status": "empty"
    },
    "stopovers": [],
    "passengers": {
      "value": null,
      "status": "empty"
    },
    "general_note": null,
    "distance_km": null,
    "duration_minutes": null
  },
  "action": {
    "action_type": "clarify_address",
    "target_slots": [
      "pickup"
    ],
    "metadata": {
      "type": "ab"
    }
  },
  "qa": null,
  "extracted": [
    {
      "slot_name": "pickup",
      "value": "Nguyễn Trãi, Hà Nội",
      "source_text": "Nguyễn Trãi, Hà Nội",
      "metadata": {
        "operation": "replace",
        "raw_full": "Nguyễn Trãi, Hà Nội"
      }
    }
  ]
}
```

## address_ward_only — lượt 1

Khách: Đón tôi tại phường Cầu Giấy, Hà Nội

Bot: Dạ em chưa xử lý được câu vừa rồi. Mình thử nói lại giúp em ạ?

Xử lý: 0.414s; chờ hạn mức: 8.583s; NLU error: {'provider': 'groq', 'code': 'provider_error'}; trạng thái: collecting; bookings: 0

```json
{
  "slots": {
    "pickup": {
      "address_name": null,
      "requested_name": null,
      "input_level": "place",
      "coords_purpose": "service_area_reference",
      "service_area_allowed": false,
      "needs_pickup_detail": false,
      "customer_composed": false,
      "raw": null,
      "formatted": null,
      "coords": null,
      "components": {},
      "note": null,
      "place_id": null,
      "gate_id": null,
      "location_precision": "unknown",
      "is_mega_poi": false,
      "default_point_used": false,
      "gate_resolved": false,
      "requires_confirmation": false,
      "clarification_kind": null,
      "candidates": [],
      "status": "empty"
    },
    "destination": {
      "address_name": null,
      "requested_name": null,
      "input_level": "place",
      "coords_purpose": "service_area_reference",
      "service_area_allowed": false,
      "needs_pickup_detail": false,
      "customer_composed": false,
      "raw": null,
      "formatted": null,
      "coords": null,
      "components": {},
      "note": null,
      "place_id": null,
      "gate_id": null,
      "location_precision": "unknown",
      "is_mega_poi": false,
      "default_point_used": false,
      "gate_resolved": false,
      "requires_confirmation": false,
      "clarification_kind": null,
      "candidates": [],
      "status": "empty"
    },
    "pickup_time": {
      "value": null,
      "raw": null,
      "anchored_at": null,
      "status": "empty"
    },
    "vehicle_type": {
      "value": null,
      "status": "empty"
    },
    "stopovers": [],
    "passengers": {
      "value": null,
      "status": "empty"
    },
    "general_note": null,
    "distance_km": null,
    "duration_minutes": null
  },
  "action": {
    "action_type": "general_reply",
    "target_slots": [],
    "metadata": {
      "type": "nlu_retry"
    }
  },
  "qa": null,
  "extracted": []
}
```

## address_province_only — lượt 1

Khách: Đón tôi tại Hà Nội

Bot: Dạ ở Thành phố Hà Nội, mình muốn đón tại xã hoặc phường nào ạ?

Xử lý: 2.052s; chờ hạn mức: 0.000s; NLU error: None; trạng thái: collecting; bookings: 0

```json
{
  "slots": {
    "pickup": {
      "address_name": null,
      "requested_name": null,
      "input_level": "province",
      "coords_purpose": "service_area_reference",
      "service_area_allowed": false,
      "needs_pickup_detail": false,
      "customer_composed": false,
      "raw": "Hà Nội",
      "formatted": "Thành phố Hà Nội",
      "coords": null,
      "components": {
        "detail": null,
        "street": null,
        "ward": null,
        "province_city": "Thành phố Hà Nội",
        "district": null
      },
      "note": null,
      "place_id": null,
      "gate_id": null,
      "location_precision": "unknown",
      "is_mega_poi": false,
      "default_point_used": false,
      "gate_resolved": false,
      "requires_confirmation": false,
      "clarification_kind": "need_ward",
      "candidates": [],
      "status": "needs_clarification"
    },
    "destination": {
      "address_name": null,
      "requested_name": null,
      "input_level": "place",
      "coords_purpose": "service_area_reference",
      "service_area_allowed": false,
      "needs_pickup_detail": false,
      "customer_composed": false,
      "raw": null,
      "formatted": null,
      "coords": null,
      "components": {},
      "note": null,
      "place_id": null,
      "gate_id": null,
      "location_precision": "unknown",
      "is_mega_poi": false,
      "default_point_used": false,
      "gate_resolved": false,
      "requires_confirmation": false,
      "clarification_kind": null,
      "candidates": [],
      "status": "empty"
    },
    "pickup_time": {
      "value": "now",
      "raw": null,
      "anchored_at": null,
      "status": "extracted"
    },
    "vehicle_type": {
      "value": null,
      "status": "empty"
    },
    "stopovers": [],
    "passengers": {
      "value": null,
      "status": "empty"
    },
    "general_note": null,
    "distance_km": null,
    "duration_minutes": null
  },
  "action": {
    "action_type": "clarify_address",
    "target_slots": [
      "pickup"
    ],
    "metadata": {
      "type": "need_ward"
    }
  },
  "qa": null,
  "extracted": [
    {
      "slot_name": "pickup",
      "value": "Hà Nội",
      "source_text": "Hà Nội",
      "metadata": {
        "operation": "replace",
        "raw_full": "Hà Nội"
      }
    }
  ]
}
```

## address_rural — lượt 1

Khách: Đón tôi tại thôn Đoài, xã Đông Anh, Hà Nội

Bot: Dạ một là Thôn Đoài; hai là 2a Trường Sa Thôn Đoài. Cả hai đều ở Xã Đông Anh, Thành phố Hà Nội. Mình chọn địa điểm một hay hai ạ?

Xử lý: 2.141s; chờ hạn mức: 7.936s; NLU error: None; trạng thái: collecting; bookings: 0

```json
{
  "slots": {
    "pickup": {
      "address_name": null,
      "requested_name": null,
      "input_level": "place",
      "coords_purpose": "service_area_reference",
      "service_area_allowed": false,
      "needs_pickup_detail": false,
      "customer_composed": false,
      "raw": "thôn Đoài, xã Đông Anh, Hà Nội",
      "formatted": null,
      "coords": null,
      "components": {},
      "note": null,
      "place_id": null,
      "gate_id": null,
      "location_precision": "unknown",
      "is_mega_poi": false,
      "default_point_used": false,
      "gate_resolved": false,
      "requires_confirmation": false,
      "clarification_kind": "ab",
      "candidates": [
        {
          "ref_id": "auto:RAkPZSoueXNqIwhbcB8NcXdTFVBWDlJvAwEgCTJdpYQLGPLyXaeVWlhZBwMDVwZSBhQFDgRTGExZAFobBAFedAdZFVVeAw",
          "name": "Thôn Đoài",
          "formatted": "Thôn Đoài, Xã Đông Anh, Thành phố Hà Nội",
          "components": {
            "detail": null,
            "street": null,
            "ward": "Xã Đông Anh",
            "province_city": "Thành phố Hà Nội",
            "district": null
          },
          "city": "Thành phố Hà Nội",
          "entry_points": [],
          "distance": 12.011203372507754,
          "source": "vietmap_v4"
        },
        {
          "ref_id": "auto:RAldCSImcWBoNWFYUxlVAQRTH1ZMAVcfVB1RBgMFSwlQCg9PVlBQBVZaVgJJUAFSCR9VFWER69KAjf9DVhA2U0ZhDvPRVhamogv2kwpZDgAcSAJbCxsNDAxYHFJUGFoYBAZcAl8OIFEJS1NZAAUOZxGkhdOW-1wFEn5V",
          "name": "2a Trường Sa Thôn Đoài",
          "formatted": "2a Trường Sa Thôn Đoài, Xã Đông Anh, Thành phố Hà Nội",
          "components": {
            "detail": null,
            "street": null,
            "ward": "Xã Đông Anh",
            "province_city": "Thành phố Hà Nội",
            "district": null
          },
          "city": "Thành phố Hà Nội",
          "entry_points": [],
          "distance": 7.2461382468608475,
          "source": "vietmap_v4"
        }
      ],
      "status": "needs_clarification"
    },
    "destination": {
      "address_name": null,
      "requested_name": null,
      "input_level": "place",
      "coords_purpose": "service_area_reference",
      "service_area_allowed": false,
      "needs_pickup_detail": false,
      "customer_composed": false,
      "raw": null,
      "formatted": null,
      "coords": null,
      "components": {},
      "note": null,
      "place_id": null,
      "gate_id": null,
      "location_precision": "unknown",
      "is_mega_poi": false,
      "default_point_used": false,
      "gate_resolved": false,
      "requires_confirmation": false,
      "clarification_kind": null,
      "candidates": [],
      "status": "empty"
    },
    "pickup_time": {
      "value": "now",
      "raw": null,
      "anchored_at": null,
      "status": "extracted"
    },
    "vehicle_type": {
      "value": null,
      "status": "empty"
    },
    "stopovers": [],
    "passengers": {
      "value": null,
      "status": "empty"
    },
    "general_note": null,
    "distance_km": null,
    "duration_minutes": null
  },
  "action": {
    "action_type": "clarify_address",
    "target_slots": [
      "pickup"
    ],
    "metadata": {
      "type": "ab"
    }
  },
  "qa": null,
  "extracted": [
    {
      "slot_name": "pickup",
      "value": "thôn Đoài, xã Đông Anh, Hà Nội",
      "source_text": "thôn Đoài, xã Đông Anh, Hà Nội",
      "metadata": {
        "operation": "replace",
        "raw_full": "thôn Đoài, xã Đông Anh, Hà Nội"
      }
    }
  ]
}
```

## address_industrial — lượt 1

Khách: Đón tôi tại cổng số 2 khu công nghiệp Bắc Thăng Long, Hà Nội

Bot: Dạ một là Khu Công Nghiệp Bắc Thăng Long, Xã Vĩnh Thanh; hai là Khu Công Nghiệp Bắc Thăng Long, Xã Thiên Lộc. Cả hai đều ở Thành phố Hà Nội. Mình chọn địa điểm một hay hai ạ?

Xử lý: 1.186s; chờ hạn mức: 7.851s; NLU error: None; trạng thái: collecting; bookings: 0

```json
{
  "slots": {
    "pickup": {
      "address_name": null,
      "requested_name": null,
      "input_level": "place",
      "coords_purpose": "service_area_reference",
      "service_area_allowed": false,
      "needs_pickup_detail": false,
      "customer_composed": false,
      "raw": "cổng số 2 khu công nghiệp Bắc Thăng Long, Hà Nội",
      "formatted": null,
      "coords": null,
      "components": {},
      "note": null,
      "place_id": null,
      "gate_id": null,
      "location_precision": "unknown",
      "is_mega_poi": false,
      "default_point_used": false,
      "gate_resolved": false,
      "requires_confirmation": false,
      "clarification_kind": "ab",
      "candidates": [
        {
          "ref_id": "auto:RAlSCTMtfAgaXlFVABVSARhQT1JYG1YVCAFIClBUVh1SDFVaClFUClUGAgYWLVoXEm73gVsEDSwGXgvMircVEiTU3J8GGGIK9udbVEMuWlxKXQlQAwMFBABRHVJUDVMdBB5dAF4EVglSA3ADXhdQCFg",
          "name": "Khu Công Nghiệp Bắc Thăng Long",
          "formatted": "Khu Công Nghiệp Bắc Thăng Long, Xã Vĩnh Thanh, Thành phố Hà Nội",
          "components": {
            "detail": null,
            "street": null,
            "ward": "Xã Vĩnh Thanh",
            "province_city": "Thành phố Hà Nội",
            "district": null
          },
          "city": "Thành phố Hà Nội",
          "entry_points": [],
          "distance": 8.746014601974014,
          "source": "vietmap_v4"
        },
        {
          "ref_id": "auto:RAlSCTMtfAgaVHMhBWJlBnIwbjEpbjR0CnsNR0Z2pYQLXxYsVQxc0tjlRRJvh4jNUQ1gXfHgQwVBeg1DVgteAFcbVwFcDQBSAV0NC1tTAgkcVgdMBRUHBAVTFVVSBFEfCnYEXhVQXQs",
          "name": "Khu Công Nghiệp Bắc Thăng Long",
          "formatted": "Khu Công Nghiệp Bắc Thăng Long, Xã Thiên Lộc, Thành phố Hà Nội",
          "components": {
            "detail": null,
            "street": null,
            "ward": "Xã Thiên Lộc",
            "province_city": "Thành phố Hà Nội",
            "district": null
          },
          "city": "Thành phố Hà Nội",
          "entry_points": [],
          "distance": 10.98904126172559,
          "source": "vietmap_v4"
        }
      ],
      "status": "needs_clarification"
    },
    "destination": {
      "address_name": null,
      "requested_name": null,
      "input_level": "place",
      "coords_purpose": "service_area_reference",
      "service_area_allowed": false,
      "needs_pickup_detail": false,
      "customer_composed": false,
      "raw": null,
      "formatted": null,
      "coords": null,
      "components": {},
      "note": null,
      "place_id": null,
      "gate_id": null,
      "location_precision": "unknown",
      "is_mega_poi": false,
      "default_point_used": false,
      "gate_resolved": false,
      "requires_confirmation": false,
      "clarification_kind": null,
      "candidates": [],
      "status": "empty"
    },
    "pickup_time": {
      "value": "now",
      "raw": null,
      "anchored_at": null,
      "status": "extracted"
    },
    "vehicle_type": {
      "value": null,
      "status": "empty"
    },
    "stopovers": [],
    "passengers": {
      "value": null,
      "status": "empty"
    },
    "general_note": null,
    "distance_km": null,
    "duration_minutes": null
  },
  "action": {
    "action_type": "clarify_address",
    "target_slots": [
      "pickup"
    ],
    "metadata": {
      "type": "ab"
    }
  },
  "qa": null,
  "extracted": [
    {
      "slot_name": "pickup",
      "value": "cổng số 2 khu công nghiệp Bắc Thăng Long, Hà Nội",
      "source_text": "cổng số 2 khu công nghiệp Bắc Thăng Long, Hà Nội",
      "metadata": {
        "operation": "replace",
        "raw_full": "cổng số 2 khu công nghiệp Bắc Thăng Long, Hà Nội"
      }
    }
  ]
}
```

## address_airport — lượt 1

Khách: Đón tôi tại sảnh A tầng 2 nhà ga T2 sân bay Nội Bài

Bot: Dạ một là Trạm Xử Lý Nước Thải Nhà Ga T2; hai là Bãi Trông Oto Ngày Và Đêm Cạnh Nhà Ga T2 Nội Bài. Cả hai đều ở Xã Nội Bài, Thành phố Hà Nội. Mình chọn địa điểm một hay hai ạ?

Xử lý: 1.411s; chờ hạn mức: 8.806s; NLU error: None; trạng thái: collecting; bookings: 0

```json
{
  "slots": {
    "pickup": {
      "address_name": null,
      "requested_name": null,
      "input_level": "place",
      "coords_purpose": "service_area_reference",
      "service_area_allowed": false,
      "needs_pickup_detail": false,
      "customer_composed": false,
      "raw": "sảnh A tầng 2 nhà ga T2 sân bay Nội Bài",
      "formatted": null,
      "coords": null,
      "components": {},
      "note": null,
      "place_id": null,
      "gate_id": null,
      "location_precision": "unknown",
      "is_mega_poi": false,
      "default_point_used": false,
      "gate_resolved": false,
      "requires_confirmation": false,
      "clarification_kind": "ab",
      "candidates": [
        {
          "ref_id": "auto:RAlSCTMtfAgZMX1XZHpwBWUoaFFRACodCmQX09yUCxA92Y3PEij2jkMs84LM3akBEnlc1I_AREIvXqGNEXcEEjIHXQtXCRhQAFUNB1FXBQQUUwRTCRwEABtUGlpYBVcZAQJTAVQOIFEJS1NZCQ",
          "name": "Trạm Xử Lý Nước Thải Nhà Ga T2",
          "formatted": "Trạm Xử Lý Nước Thải Nhà Ga T2, Xã Nội Bài, Thành phố Hà Nội",
          "components": {
            "detail": null,
            "street": null,
            "ward": "Xã Nội Bài",
            "province_city": "Thành phố Hà Nội",
            "district": null
          },
          "city": "Thành phố Hà Nội",
          "entry_points": [],
          "distance": 21.567615393071083,
          "source": "vietmap_v4"
        },
        {
          "ref_id": "auto:RAlSCTMtfAgbXwtWV0xSBxhaGQcCG1ZIBARIC1QEBR1XXAJaBgANAgBbBwIWJPHBWw1gR_bXQwVBeRZCEX4C8cZMRmammBamoqefXkMh1IiMCFpCfEX3lRUkTEI1BEJj0Iv8W0Z3pZAMAw1QA0oHAlpUAgscXQNSBwMDDQRXFFRXDSRMXUMACV0",
          "name": "Bãi Trông Oto Ngày Và Đêm Cạnh Nhà Ga T2 Nội Bài",
          "formatted": "Bãi Trông Oto Ngày Và Đêm Cạnh Nhà Ga T2 Nội Bài, Xã Nội Bài, Thành phố Hà Nội",
          "components": {
            "detail": null,
            "street": null,
            "ward": "Xã Nội Bài",
            "province_city": "Thành phố Hà Nội",
            "district": null
          },
          "city": "Thành phố Hà Nội",
          "entry_points": [],
          "distance": 21.252690672708237,
          "source": "vietmap_v4"
        }
      ],
      "status": "needs_clarification"
    },
    "destination": {
      "address_name": null,
      "requested_name": null,
      "input_level": "place",
      "coords_purpose": "service_area_reference",
      "service_area_allowed": false,
      "needs_pickup_detail": false,
      "customer_composed": false,
      "raw": null,
      "formatted": null,
      "coords": null,
      "components": {},
      "note": null,
      "place_id": null,
      "gate_id": null,
      "location_precision": "unknown",
      "is_mega_poi": false,
      "default_point_used": false,
      "gate_resolved": false,
      "requires_confirmation": false,
      "clarification_kind": null,
      "candidates": [],
      "status": "empty"
    },
    "pickup_time": {
      "value": "now",
      "raw": null,
      "anchored_at": null,
      "status": "extracted"
    },
    "vehicle_type": {
      "value": null,
      "status": "empty"
    },
    "stopovers": [],
    "passengers": {
      "value": null,
      "status": "empty"
    },
    "general_note": null,
    "distance_km": null,
    "duration_minutes": null
  },
  "action": {
    "action_type": "clarify_address",
    "target_slots": [
      "pickup"
    ],
    "metadata": {
      "type": "ab"
    }
  },
  "qa": null,
  "extracted": [
    {
      "slot_name": "pickup",
      "value": "sảnh A tầng 2 nhà ga T2 sân bay Nội Bài",
      "source_text": "sảnh A tầng 2 nhà ga T2 sân bay Nội Bài",
      "metadata": {
        "operation": "replace",
        "raw_full": "sảnh A tầng 2 nhà ga T2 sân bay Nội Bài"
      }
    }
  ]
}
```

## address_hospital — lượt 1

Khách: Đón tôi tại cổng cấp cứu Bệnh viện Bạch Mai, Hà Nội

Bot: Dạ một là Cổng Cấp Cứu Bệnh Viện Bạch Mai Đường Giải Phóng; hai là Cổng Cấp Cứu Bệnh Viện Thanh Nhàn Phố Thanh Nhàn. Cả hai đều ở Phường Bạch Mai, Thành phố Hà Nội. Mình chọn địa điểm một hay hai ạ?

Xử lý: 1.661s; chờ hạn mức: 8.579s; NLU error: None; trạng thái: collecting; bookings: 0

```json
{
  "slots": {
    "pickup": {
      "address_name": null,
      "requested_name": null,
      "input_level": "place",
      "coords_purpose": "service_area_reference",
      "service_area_allowed": false,
      "needs_pickup_detail": false,
      "customer_composed": false,
      "raw": "cổng cấp cứu Bệnh viện Bạch Mai, Hà Nội",
      "formatted": null,
      "coords": null,
      "components": {},
      "note": null,
      "place_id": null,
      "gate_id": null,
      "location_precision": "unknown",
      "is_mega_poi": false,
      "default_point_used": false,
      "gate_resolved": false,
      "requires_confirmation": false,
      "clarification_kind": "ab",
      "candidates": [
        {
          "ref_id": "auto:RAkPdi02Z2tyNn0rfHkOdgxbaSBWc1RoCXZXAFcMVgsm2Y33XAMVcILYkEINJdPZm1gUd9TYqgwJFjRE0IviXEZ3h4rEW15CfwVcE6fy84LM3a8MVQ1zXNTZjgtBZgrugl4CCV0HVx5VCARSAVYBAlVSBQIdUQVZAx0BGw1XHFNRBFIeAgBVAlYNXXYEVEUHCV_xo6XS1ImwCFVCdUTVj5YKDTIJ9dFDVg",
          "name": "Cổng Cấp Cứu Bệnh Viện Bạch Mai Đường Giải Phóng",
          "formatted": "Cổng Cấp Cứu Bệnh Viện Bạch Mai Đường Giải Phóng, Phường Bạch Mai, Thành phố Hà Nội",
          "components": {
            "detail": null,
            "street": null,
            "ward": "Phường Bạch Mai",
            "province_city": "Thành phố Hà Nội",
            "district": null
          },
          "city": "Thành phố Hà Nội",
          "entry_points": [],
          "distance": 3.938683643364879,
          "source": "vietmap_v4"
        },
        {
          "ref_id": "auto:RAkPdi02Z2tyNn0rfHkODAIiGFtSA1sVAHQjcV8AVQsm2Y33XAMVcILYkEINJdPZm1gUd9TYqgwJFjRE0IviXEZhDlELUBYsWqeVXUMyXdOW9xI2WkxaXRUtRaHBWFkWAwFLAlYHXgNTAQVVAlQFA1dZBAIYSApXChUABQVTGVJRBlIbCnYEXhVQXQs1UNfZo0RhWwIMXRJjDvHCXA",
          "name": "Cổng Cấp Cứu Bệnh Viện Thanh Nhàn Phố Thanh Nhàn",
          "formatted": "Cổng Cấp Cứu Bệnh Viện Thanh Nhàn Phố Thanh Nhàn, Phường Bạch Mai, Thành phố Hà Nội",
          "components": {
            "detail": null,
            "street": null,
            "ward": "Phường Bạch Mai",
            "province_city": "Thành phố Hà Nội",
            "district": null
          },
          "city": "Thành phố Hà Nội",
          "entry_points": [],
          "distance": 4.506098861199387,
          "source": "vietmap_v4"
        }
      ],
      "status": "needs_clarification"
    },
    "destination": {
      "address_name": null,
      "requested_name": null,
      "input_level": "place",
      "coords_purpose": "service_area_reference",
      "service_area_allowed": false,
      "needs_pickup_detail": false,
      "customer_composed": false,
      "raw": null,
      "formatted": null,
      "coords": null,
      "components": {},
      "note": null,
      "place_id": null,
      "gate_id": null,
      "location_precision": "unknown",
      "is_mega_poi": false,
      "default_point_used": false,
      "gate_resolved": false,
      "requires_confirmation": false,
      "clarification_kind": null,
      "candidates": [],
      "status": "empty"
    },
    "pickup_time": {
      "value": "now",
      "raw": null,
      "anchored_at": null,
      "status": "extracted"
    },
    "vehicle_type": {
      "value": null,
      "status": "empty"
    },
    "stopovers": [],
    "passengers": {
      "value": null,
      "status": "empty"
    },
    "general_note": null,
    "distance_km": null,
    "duration_minutes": null
  },
  "action": {
    "action_type": "clarify_address",
    "target_slots": [
      "pickup"
    ],
    "metadata": {
      "type": "ab"
    }
  },
  "qa": null,
  "extracted": [
    {
      "slot_name": "pickup",
      "value": "cổng cấp cứu Bệnh viện Bạch Mai, Hà Nội",
      "source_text": "cổng cấp cứu Bệnh viện Bạch Mai, Hà Nội",
      "metadata": {
        "operation": "replace",
        "raw_full": "cổng cấp cứu Bệnh viện Bạch Mai, Hà Nội"
      }
    }
  ]
}
```

## address_hospital_branch — lượt 1

Khách: Đón tôi tại Bệnh viện K cơ sở Tân Triều, Hà Nội

Bot: Dạ một là Bệnh Viện K Cơ Sở Tân Triều Phường Thanh Liệt; hai là Cổng Sau Phạm Tu Bệnh Viện K Cơ Sở Tân Triều Phường Thanh Liệt. Cả hai đều ở Thành phố Hà Nội. Mình chọn địa điểm một hay hai ạ?

Xử lý: 1.661s; chờ hạn mức: 8.317s; NLU error: None; trạng thái: collecting; bookings: 0

```json
{
  "slots": {
    "pickup": {
      "address_name": null,
      "requested_name": null,
      "input_level": "place",
      "coords_purpose": "service_area_reference",
      "service_area_allowed": false,
      "needs_pickup_detail": false,
      "customer_composed": false,
      "raw": "Bệnh viện K cơ sở Tân Triều, Hà Nội",
      "formatted": null,
      "coords": null,
      "components": {},
      "note": null,
      "place_id": null,
      "gate_id": null,
      "location_precision": "unknown",
      "is_mega_poi": false,
      "default_point_used": false,
      "gate_resolved": false,
      "requires_confirmation": false,
      "clarification_kind": "ab",
      "candidates": [
        {
          "ref_id": "auto:RAkPYywrD3YfJ3NXcBwEd3RWHFNTBycWc9HetQhdRmYM2Y3lXER-EyCklBJ-h4n9Enn3l1tDeRAI19msRAteAFYbXwZXDwdVAFQAA1NSBQYaXQNSBwMDDA1UGFdYA1odAQBVBV1zB1wWXQ1Z",
          "name": "Bệnh Viện K Cơ Sở Tân Triều",
          "formatted": "Bệnh Viện K Cơ Sở Tân Triều Phường Thanh Liệt, Thành phố Hà Nội",
          "components": {
            "detail": null,
            "street": null,
            "ward": "Phường Thanh Liệt",
            "province_city": "Thành phố Hà Nội",
            "district": null
          },
          "city": "Thành phố Hà Nội",
          "entry_points": [],
          "distance": 9.350762074306814,
          "source": "vietmap_v4"
        },
        {
          "ref_id": "auto:RAkPdi02Z2tyNn0rfHkODHBSGVJSASYdcAYgAycMUQsm2Y33XAMVYAIXFWJFh4jDXw1gQBUhzNnmWAoNZ1mEieFbRntFe_DDEjfUiPxCYfGPCBI2QETVjrQWFllTBkwUBwVVBlIEXwRVCAZSAV8EA1ZMAgsUVQRSAxUGBQVTHVZacANBQlVeCaKloICEg6sMVURlW4LYlF8NMkc",
          "name": "Cổng Sau Phạm Tu Bệnh Viện K Cơ Sở Tân Triều",
          "formatted": "Cổng Sau Phạm Tu Bệnh Viện K Cơ Sở Tân Triều Phường Thanh Liệt, Thành phố Hà Nội",
          "components": {
            "detail": null,
            "street": null,
            "ward": "Phường Thanh Liệt",
            "province_city": "Thành phố Hà Nội",
            "district": null
          },
          "city": "Thành phố Hà Nội",
          "entry_points": [],
          "distance": 9.090029189112933,
          "source": "vietmap_v4"
        }
      ],
      "status": "needs_clarification"
    },
    "destination": {
      "address_name": null,
      "requested_name": null,
      "input_level": "place",
      "coords_purpose": "service_area_reference",
      "service_area_allowed": false,
      "needs_pickup_detail": false,
      "customer_composed": false,
      "raw": null,
      "formatted": null,
      "coords": null,
      "components": {},
      "note": null,
      "place_id": null,
      "gate_id": null,
      "location_precision": "unknown",
      "is_mega_poi": false,
      "default_point_used": false,
      "gate_resolved": false,
      "requires_confirmation": false,
      "clarification_kind": null,
      "candidates": [],
      "status": "empty"
    },
    "pickup_time": {
      "value": "now",
      "raw": null,
      "anchored_at": null,
      "status": "extracted"
    },
    "vehicle_type": {
      "value": null,
      "status": "empty"
    },
    "stopovers": [],
    "passengers": {
      "value": null,
      "status": "empty"
    },
    "general_note": null,
    "distance_km": null,
    "duration_minutes": null
  },
  "action": {
    "action_type": "clarify_address",
    "target_slots": [
      "pickup"
    ],
    "metadata": {
      "type": "ab"
    }
  },
  "qa": null,
  "extracted": [
    {
      "slot_name": "pickup",
      "value": "Bệnh viện K cơ sở Tân Triều, Hà Nội",
      "source_text": "Bệnh viện K cơ sở Tân Triều, Hà Nội",
      "metadata": {
        "operation": "replace",
        "raw_full": "Bệnh viện K cơ sở Tân Triều, Hà Nội"
      }
    }
  ]
}
```

## address_station — lượt 1

Khách: Đón tôi tại cửa chính Ga Hà Nội

Bot: Dạ một là Tiệm Nail Mi Của Chinh, Phường Đại Mỗ; hai là Cửa Hàng Khóa Cửa Chính Nguyệt, Phường Xuân Phương. Cả hai đều ở Thành phố Hà Nội. Mình chọn địa điểm một hay hai ạ?

Xử lý: 2.785s; chờ hạn mức: 8.327s; NLU error: None; trạng thái: collecting; bookings: 0

```json
{
  "slots": {
    "pickup": {
      "address_name": null,
      "requested_name": null,
      "input_level": "place",
      "coords_purpose": "service_area_reference",
      "service_area_allowed": false,
      "needs_pickup_detail": false,
      "customer_composed": false,
      "raw": "cửa chính Ga Hà Nội",
      "formatted": null,
      "coords": null,
      "components": {},
      "note": null,
      "place_id": null,
      "gate_id": null,
      "location_precision": "unknown",
      "is_mega_poi": false,
      "default_point_used": false,
      "gate_resolved": false,
      "requires_confirmation": false,
      "clarification_kind": "ab",
      "candidates": [
        {
          "ref_id": "auto:RAlSCTMtfAhkEhxSCxtXQgcIWxgFWBVaCmQM092yCxArWV8OEilcEyCDjpVMRnEKW0NcDg5RHUxYDlUUAwdSAVUCUAJRAwdSB0oCClBQBQQZUgFbBhZyVFkQSFla",
          "name": "Tiệm Nail Mi Của Chinh",
          "formatted": "Tiệm Nail Mi Của Chinh, Phường Đại Mỗ, Thành phố Hà Nội",
          "components": {
            "detail": null,
            "street": null,
            "ward": "Phường Đại Mỗ",
            "province_city": "Thành phố Hà Nội",
            "district": null
          },
          "city": "Thành phố Hà Nội",
          "entry_points": [],
          "distance": 7.379241354783517,
          "source": "vietmap_v4"
        },
        {
          "ref_id": "auto:RAlSCTMtfAgcPgpSa25xc3AwHSQ3AlNlCnOEictURnimmFgFEi9d8NADFXHM3Z8DEm5c9pgNRUIvURdU0IviRl0OVAFLCAVXAFQCB1RXAgseUAlTAhgaAgBTGVRSAVceCANcCSBUCkMAAw0",
          "name": "Cửa Hàng Khóa Cửa Chính Nguyệt",
          "formatted": "Cửa Hàng Khóa Cửa Chính Nguyệt, Phường Xuân Phương, Thành phố Hà Nội",
          "components": {
            "detail": null,
            "street": null,
            "ward": "Phường Xuân Phương",
            "province_city": "Thành phố Hà Nội",
            "district": null
          },
          "city": "Thành phố Hà Nội",
          "entry_points": [],
          "distance": 9.694250621876385,
          "source": "vietmap_v4"
        }
      ],
      "status": "needs_clarification"
    },
    "destination": {
      "address_name": null,
      "requested_name": null,
      "input_level": "place",
      "coords_purpose": "service_area_reference",
      "service_area_allowed": false,
      "needs_pickup_detail": false,
      "customer_composed": false,
      "raw": null,
      "formatted": null,
      "coords": null,
      "components": {},
      "note": null,
      "place_id": null,
      "gate_id": null,
      "location_precision": "unknown",
      "is_mega_poi": false,
      "default_point_used": false,
      "gate_resolved": false,
      "requires_confirmation": false,
      "clarification_kind": null,
      "candidates": [],
      "status": "empty"
    },
    "pickup_time": {
      "value": "now",
      "raw": null,
      "anchored_at": null,
      "status": "extracted"
    },
    "vehicle_type": {
      "value": null,
      "status": "empty"
    },
    "stopovers": [],
    "passengers": {
      "value": null,
      "status": "empty"
    },
    "general_note": null,
    "distance_km": null,
    "duration_minutes": null
  },
  "action": {
    "action_type": "clarify_address",
    "target_slots": [
      "pickup"
    ],
    "metadata": {
      "type": "ab"
    }
  },
  "qa": null,
  "extracted": [
    {
      "slot_name": "pickup",
      "value": "cửa chính Ga Hà Nội",
      "source_text": "cửa chính Ga Hà Nội",
      "metadata": {
        "operation": "replace",
        "raw_full": "cửa chính Ga Hà Nội"
      }
    }
  ]
}
```

## address_bus_station — lượt 1

Khách: Đón tôi tại bến xe Mỹ Đình, Hà Nội

Bot: Dạ một là Bến Xe Khách Mỹ Đình; hai là Bãi Gửi Xe Bến Xe Bến Xe Khách Mỹ Đình Phạm Hùng. Cả hai đều ở Phường Từ Liêm, Thành phố Hà Nội. Mình chọn địa điểm một hay hai ạ?

Xử lý: 0.970s; chờ hạn mức: 7.201s; NLU error: None; trạng thái: collecting; bookings: 0

```json
{
  "slots": {
    "pickup": {
      "address_name": null,
      "requested_name": null,
      "input_level": "place",
      "coords_purpose": "service_area_reference",
      "service_area_allowed": false,
      "needs_pickup_detail": false,
      "customer_composed": false,
      "raw": "bến xe Mỹ Đình, Hà Nội",
      "formatted": null,
      "coords": null,
      "components": {},
      "note": null,
      "place_id": null,
      "gate_id": null,
      "location_precision": "unknown",
      "is_mega_poi": false,
      "default_point_used": false,
      "gate_resolved": false,
      "requires_confirmation": false,
      "clarification_kind": "ab",
      "candidates": [
        {
          "ref_id": "auto:RAkPYywrDwFpVndUcG8DDXBVHycndFIWc9HfjQgVPlVFc16hkwddEy6DjosNoqKhnkNcDg5RHExRBFocBgZSAFUFVgBVDg1TAlEbBFRaAgUcUQtbAh0EBQ1YawMNRQcWCg",
          "name": "Bến Xe Khách Mỹ Đình",
          "formatted": "Bến Xe Khách Mỹ Đình, Phường Từ Liêm, Thành phố Hà Nội",
          "components": {
            "detail": null,
            "street": null,
            "ward": "Phường Từ Liêm",
            "province_city": "Thành phố Hà Nội",
            "district": null
          },
          "city": "Thành phố Hà Nội",
          "entry_points": [],
          "distance": 6.6165789897759675,
          "source": "vietmap_v4"
        },
        {
          "ref_id": "auto:RAkPYywrD3EZUndUdG9wcwRRH1dWcyMWc_PGW0Zyh4vIURY6V0R30tndWxJ1AxIg05eLWxU7SEIqXqGMUlhFf4eO3xChqPXOXAwOYwuDj5NARnqhi0NTDgdSA1JTAVoZBAJTB1YFVgBQCw1TAlEbBFRaDQQbUgZbAh0EBQ1YawMNRQcWCmAN09yUCxAt-48MVQ",
          "name": "Bãi Gửi Xe Bến Xe Bến Xe Khách Mỹ Đình",
          "formatted": "Bãi Gửi Xe Bến Xe Bến Xe Khách Mỹ Đình Phạm Hùng, Phường Từ Liêm, Thành phố Hà Nội",
          "components": {
            "detail": null,
            "street": null,
            "ward": "Phường Từ Liêm",
            "province_city": "Thành phố Hà Nội",
            "district": null
          },
          "city": "Thành phố Hà Nội",
          "entry_points": [],
          "distance": 6.611889131342514,
          "source": "vietmap_v4"
        }
      ],
      "status": "needs_clarification"
    },
    "destination": {
      "address_name": null,
      "requested_name": null,
      "input_level": "place",
      "coords_purpose": "service_area_reference",
      "service_area_allowed": false,
      "needs_pickup_detail": false,
      "customer_composed": false,
      "raw": null,
      "formatted": null,
      "coords": null,
      "components": {},
      "note": null,
      "place_id": null,
      "gate_id": null,
      "location_precision": "unknown",
      "is_mega_poi": false,
      "default_point_used": false,
      "gate_resolved": false,
      "requires_confirmation": false,
      "clarification_kind": null,
      "candidates": [],
      "status": "empty"
    },
    "pickup_time": {
      "value": "now",
      "raw": null,
      "anchored_at": null,
      "status": "extracted"
    },
    "vehicle_type": {
      "value": null,
      "status": "empty"
    },
    "stopovers": [],
    "passengers": {
      "value": null,
      "status": "empty"
    },
    "general_note": null,
    "distance_km": null,
    "duration_minutes": null
  },
  "action": {
    "action_type": "clarify_address",
    "target_slots": [
      "pickup"
    ],
    "metadata": {
      "type": "ab"
    }
  },
  "qa": null,
  "extracted": [
    {
      "slot_name": "pickup",
      "value": "bến xe Mỹ Đình, Hà Nội",
      "source_text": "bến xe Mỹ Đình, Hà Nội",
      "metadata": {
        "operation": "replace",
        "raw_full": "bến xe Mỹ Đình, Hà Nội"
      }
    }
  ]
}
```

## address_mall — lượt 1

Khách: Đón tôi tại Vincom Mega Mall Royal City

Bot: Dạ một là Vincom Mega Mall Royal City; hai là Vinpearlland Bowling Vincom Mega Mall Royal City. Cả hai đều ở Phường Thanh Xuân, Thành phố Hà Nội. Mình chọn địa điểm một hay hai ạ?

Xử lý: 1.034s; chờ hạn mức: 9.016s; NLU error: None; trạng thái: collecting; bookings: 0

```json
{
  "slots": {
    "pickup": {
      "address_name": null,
      "requested_name": null,
      "input_level": "place",
      "coords_purpose": "service_area_reference",
      "service_area_allowed": false,
      "needs_pickup_detail": false,
      "customer_composed": false,
      "raw": "Vincom Mega Mall Royal City",
      "formatted": null,
      "coords": null,
      "components": {},
      "note": null,
      "place_id": null,
      "gate_id": null,
      "location_precision": "unknown",
      "is_mega_poi": false,
      "default_point_used": false,
      "gate_resolved": false,
      "requires_confirmation": false,
      "clarification_kind": "ab",
      "candidates": [
        {
          "ref_id": "auto:RAkPYywrDwIbVgVVAxRycAZVGlAiBlsWZ1kLUQlYRn0AX1dCfwVZX0MwWktMChIhW1lNDg5RHExRBlMUCANRA14FVgBVDA1TAlEbC1JXBAMeVwVSAh0EBQJYawMNRQcWCg",
          "name": "Vincom Mega Mall Royal City",
          "formatted": "Vincom Mega Mall Royal City, Phường Thanh Xuân, Thành phố Hà Nội",
          "components": {
            "detail": null,
            "street": null,
            "ward": "Phường Thanh Xuân",
            "province_city": "Thành phố Hà Nội",
            "district": null
          },
          "city": "Thành phố Hà Nội",
          "entry_points": [],
          "distance": 4.647638579477797,
          "source": "vietmap_v4"
        },
        {
          "ref_id": "auto:RAkPYywrDwEZIAZVcGgAcAxaG1FWAScWZ1kLQgNUFFwJWVgGEiZaRA8LW1UNMFsMUUJZFXgGSgNBewNBXRA3XR9UChAmUUIbCV8HAk1SBQAUUgZaBR8EBQVTGFVaB1IYHwhUB1cCXwBcAAZSAlQBCCUDWUFIXQk",
          "name": "Vinpearlland Bowling Vincom Mega Mall Royal City",
          "formatted": "Vinpearlland Bowling Vincom Mega Mall Royal City, Phường Thanh Xuân, Thành phố Hà Nội",
          "components": {
            "detail": null,
            "street": null,
            "ward": "Phường Thanh Xuân",
            "province_city": "Thành phố Hà Nội",
            "district": null
          },
          "city": "Thành phố Hà Nội",
          "entry_points": [],
          "distance": 4.5545650517337375,
          "source": "vietmap_v4"
        }
      ],
      "status": "needs_clarification"
    },
    "destination": {
      "address_name": null,
      "requested_name": null,
      "input_level": "place",
      "coords_purpose": "service_area_reference",
      "service_area_allowed": false,
      "needs_pickup_detail": false,
      "customer_composed": false,
      "raw": null,
      "formatted": null,
      "coords": null,
      "components": {},
      "note": null,
      "place_id": null,
      "gate_id": null,
      "location_precision": "unknown",
      "is_mega_poi": false,
      "default_point_used": false,
      "gate_resolved": false,
      "requires_confirmation": false,
      "clarification_kind": null,
      "candidates": [],
      "status": "empty"
    },
    "pickup_time": {
      "value": "now",
      "raw": null,
      "anchored_at": null,
      "status": "extracted"
    },
    "vehicle_type": {
      "value": null,
      "status": "empty"
    },
    "stopovers": [],
    "passengers": {
      "value": null,
      "status": "empty"
    },
    "general_note": null,
    "distance_km": null,
    "duration_minutes": null
  },
  "action": {
    "action_type": "clarify_address",
    "target_slots": [
      "pickup"
    ],
    "metadata": {
      "type": "ab"
    }
  },
  "qa": null,
  "extracted": [
    {
      "slot_name": "pickup",
      "value": "Vincom Mega Mall Royal City",
      "source_text": "Vincom Mega Mall Royal City",
      "metadata": {
        "operation": "replace",
        "raw_full": "Vincom Mega Mall Royal City"
      }
    }
  ]
}
```

## address_generic_chain — lượt 1

Khách: Đón tôi tại Vincom

Bot: Dạ một là Vincom Center Bà Triệu, Phường Hai Bà Trưng; hai là Vincom Mega Mall Royal City, Phường Thanh Xuân. Cả hai đều ở Hà Nội. Mình chọn địa điểm một hay hai ạ?

Xử lý: 2.166s; chờ hạn mức: 8.956s; NLU error: None; trạng thái: collecting; bookings: 0

```json
{
  "slots": {
    "pickup": {
      "address_name": null,
      "requested_name": null,
      "input_level": "place",
      "coords_purpose": "service_area_reference",
      "service_area_allowed": false,
      "needs_pickup_detail": false,
      "customer_composed": false,
      "raw": "Vincom",
      "formatted": null,
      "coords": null,
      "components": {},
      "note": null,
      "place_id": null,
      "gate_id": null,
      "location_precision": "unknown",
      "is_mega_poi": false,
      "default_point_used": false,
      "gate_resolved": false,
      "requires_confirmation": false,
      "clarification_kind": "ab",
      "candidates": [
        {
          "place_id": "vincom_ba_trieu_hn",
          "name": "Vincom Center Bà Triệu",
          "formatted": "Vincom Center Bà Triệu, Phường Hai Bà Trưng, Hà Nội",
          "city": "Hà Nội",
          "coords": null,
          "components": {
            "ward": "Phường Hai Bà Trưng",
            "province_city": "Hà Nội"
          },
          "is_mega_poi": true,
          "location_precision": "anchor",
          "source": "poi_catalog",
          "service_area_allowed": null,
          "catalog_entry": true
        },
        {
          "place_id": "vincom_royal_city_hn",
          "name": "Vincom Mega Mall Royal City",
          "formatted": "Vincom Mega Mall Royal City, Phường Thanh Xuân, Hà Nội",
          "city": "Hà Nội",
          "coords": null,
          "components": {
            "ward": "Phường Thanh Xuân",
            "province_city": "Hà Nội"
          },
          "is_mega_poi": true,
          "location_precision": "anchor",
          "source": "poi_catalog",
          "service_area_allowed": null,
          "catalog_entry": true
        }
      ],
      "status": "needs_clarification"
    },
    "destination": {
      "address_name": null,
      "requested_name": null,
      "input_level": "place",
      "coords_purpose": "service_area_reference",
      "service_area_allowed": false,
      "needs_pickup_detail": false,
      "customer_composed": false,
      "raw": null,
      "formatted": null,
      "coords": null,
      "components": {},
      "note": null,
      "place_id": null,
      "gate_id": null,
      "location_precision": "unknown",
      "is_mega_poi": false,
      "default_point_used": false,
      "gate_resolved": false,
      "requires_confirmation": false,
      "clarification_kind": null,
      "candidates": [],
      "status": "empty"
    },
    "pickup_time": {
      "value": "now",
      "raw": null,
      "anchored_at": null,
      "status": "extracted"
    },
    "vehicle_type": {
      "value": null,
      "status": "empty"
    },
    "stopovers": [],
    "passengers": {
      "value": null,
      "status": "empty"
    },
    "general_note": null,
    "distance_km": null,
    "duration_minutes": null
  },
  "action": {
    "action_type": "clarify_address",
    "target_slots": [
      "pickup"
    ],
    "metadata": {
      "type": "ab"
    }
  },
  "qa": null,
  "extracted": [
    {
      "slot_name": "pickup",
      "value": "Vincom",
      "source_text": "Vincom",
      "metadata": {
        "operation": "replace",
        "raw_full": "Vincom"
      }
    }
  ]
}
```

## address_coffee_chain — lượt 1

Khách: Đón tôi tại Highlands Coffee, Hà Nội

Bot: Dạ một là Highlands Coffee, Phường Ba Đình; hai là Highland Coffee, Phường Hoàn Kiếm. Cả hai đều ở Thành phố Hà Nội. Mình chọn địa điểm một hay hai ạ?

Xử lý: 2.494s; chờ hạn mức: 7.778s; NLU error: None; trạng thái: collecting; bookings: 0

```json
{
  "slots": {
    "pickup": {
      "address_name": null,
      "requested_name": null,
      "input_level": "place",
      "coords_purpose": "service_area_reference",
      "service_area_allowed": false,
      "needs_pickup_detail": false,
      "customer_composed": false,
      "raw": "Highlands Coffee, Hà Nội",
      "formatted": null,
      "coords": null,
      "components": {},
      "note": null,
      "place_id": null,
      "gate_id": null,
      "location_precision": "unknown",
      "is_mega_poi": false,
      "default_point_used": false,
      "gate_resolved": false,
      "requires_confirmation": false,
      "clarification_kind": "ab",
      "candidates": [
        {
          "ref_id": "auto:RAkPYywrDwJrV3ZXc2sCdHEhHCBXBCEWeVkCWgpUCFQWGHUNVAJQVlhZBwMDVgFQAB8MBAFWHVJRBlEeCgFVB0gNVQlTDQVTBFMFA1NSAAlrB14RVxYP",
          "name": "Highlands Coffee",
          "formatted": "Highlands Coffee, Phường Ba Đình, Thành phố Hà Nội",
          "components": {
            "detail": null,
            "street": null,
            "ward": "Phường Ba Đình",
            "province_city": "Thành phố Hà Nội",
            "district": null
          },
          "city": "Thành phố Hà Nội",
          "entry_points": [],
          "distance": 0.6053570801829419,
          "source": "vietmap_v4"
        },
        {
          "ref_id": "auto:RAlSCTMtfAgfImcrY3xjAn81byZTelppCngMVQ5ZB14BGHUNVAJQVlhZBwMDVgFQCxwFAgJaHFFXB1kcAQVLClIAUwRQCw5TAVQNCCUDWUFIXQk",
          "name": "Highland Coffee",
          "formatted": "Highland Coffee, Phường Hoàn Kiếm, Thành phố Hà Nội",
          "components": {
            "detail": null,
            "street": null,
            "ward": "Phường Hoàn Kiếm",
            "province_city": "Thành phố Hà Nội",
            "district": null
          },
          "city": "Thành phố Hà Nội",
          "entry_points": [],
          "distance": 1.016229169188129,
          "source": "vietmap_v4"
        }
      ],
      "status": "needs_clarification"
    },
    "destination": {
      "address_name": null,
      "requested_name": null,
      "input_level": "place",
      "coords_purpose": "service_area_reference",
      "service_area_allowed": false,
      "needs_pickup_detail": false,
      "customer_composed": false,
      "raw": null,
      "formatted": null,
      "coords": null,
      "components": {},
      "note": null,
      "place_id": null,
      "gate_id": null,
      "location_precision": "unknown",
      "is_mega_poi": false,
      "default_point_used": false,
      "gate_resolved": false,
      "requires_confirmation": false,
      "clarification_kind": null,
      "candidates": [],
      "status": "empty"
    },
    "pickup_time": {
      "value": "now",
      "raw": null,
      "anchored_at": null,
      "status": "extracted"
    },
    "vehicle_type": {
      "value": null,
      "status": "empty"
    },
    "stopovers": [],
    "passengers": {
      "value": null,
      "status": "empty"
    },
    "general_note": null,
    "distance_km": null,
    "duration_minutes": null
  },
  "action": {
    "action_type": "clarify_address",
    "target_slots": [
      "pickup"
    ],
    "metadata": {
      "type": "ab"
    }
  },
  "qa": null,
  "extracted": [
    {
      "slot_name": "pickup",
      "value": "Highlands Coffee, Hà Nội",
      "source_text": "Highlands Coffee, Hà Nội",
      "metadata": {
        "operation": "replace",
        "raw_full": "Highlands Coffee, Hà Nội"
      }
    }
  ]
}
```

## address_hotel — lượt 1

Khách: Đón tôi tại khách sạn Metropole Hà Nội

Bot: Dạ một là Khách Sạn Metropole Hà Nội; hai là Khách Sạn Sofitel Metropole Hanoi. Cả hai đều ở Phường Hoàn Kiếm, Thành phố Hà Nội. Mình chọn địa điểm một hay hai ạ?

Xử lý: 2.521s; chờ hạn mức: 7.460s; NLU error: None; trạng thái: collecting; bookings: 0

```json
{
  "slots": {
    "pickup": {
      "address_name": null,
      "requested_name": null,
      "input_level": "place",
      "coords_purpose": "service_area_reference",
      "service_area_allowed": false,
      "needs_pickup_detail": false,
      "customer_composed": false,
      "raw": "khách sạn Metropole Hà Nội",
      "formatted": null,
      "coords": null,
      "components": {},
      "note": null,
      "place_id": null,
      "gate_id": null,
      "location_precision": "unknown",
      "is_mega_poi": false,
      "default_point_used": false,
      "gate_resolved": false,
      "requires_confirmation": false,
      "clarification_kind": "ab",
      "candidates": [
        {
          "ref_id": "auto:RAkPYywrD3MeIgRQBx8GdHdSGlNTdCcWelimkwVdRmOEgpcMEilQRxENRV1BAxIq8Y0Ue9TYtAtaDVAcHwBXB1AGXgZdDAZSAlQABFhTBQcDXgdUBx8BAQFWHVJRBlcWd1EJQQMOXQ",
          "name": "Khách Sạn Metropole Hà Nội",
          "formatted": "Khách Sạn Metropole Hà Nội, Phường Hoàn Kiếm, Thành phố Hà Nội",
          "components": {
            "detail": null,
            "street": null,
            "ward": "Phường Hoàn Kiếm",
            "province_city": "Thành phố Hà Nội",
            "district": null
          },
          "city": "Thành phố Hà Nội",
          "entry_points": [],
          "distance": 2.4801628654634005,
          "source": "vietmap_v4"
        },
        {
          "ref_id": "auto:RAlSCTMtfAhkEhxSVkNYDFpSWlUWUAhZCnsN8cdWDhA22YzDXERmXAULQVdBRn8HRl9bRVoPSEIpVwxCWAteAFcbVgJQDAJWCVUFBk1aAAceUAZZdExYRlBYFg",
          "name": "Khách Sạn Sofitel Metropole Hanoi",
          "formatted": "Khách Sạn Sofitel Metropole Hanoi, Phường Hoàn Kiếm, Thành phố Hà Nội",
          "components": {
            "detail": null,
            "street": null,
            "ward": "Phường Hoàn Kiếm",
            "province_city": "Thành phố Hà Nội",
            "district": null
          },
          "city": "Thành phố Hà Nội",
          "entry_points": [],
          "distance": 2.3825078345480777,
          "source": "vietmap_v4"
        }
      ],
      "status": "needs_clarification"
    },
    "destination": {
      "address_name": null,
      "requested_name": null,
      "input_level": "place",
      "coords_purpose": "service_area_reference",
      "service_area_allowed": false,
      "needs_pickup_detail": false,
      "customer_composed": false,
      "raw": null,
      "formatted": null,
      "coords": null,
      "components": {},
      "note": null,
      "place_id": null,
      "gate_id": null,
      "location_precision": "unknown",
      "is_mega_poi": false,
      "default_point_used": false,
      "gate_resolved": false,
      "requires_confirmation": false,
      "clarification_kind": null,
      "candidates": [],
      "status": "empty"
    },
    "pickup_time": {
      "value": "now",
      "raw": null,
      "anchored_at": null,
      "status": "extracted"
    },
    "vehicle_type": {
      "value": null,
      "status": "empty"
    },
    "stopovers": [],
    "passengers": {
      "value": null,
      "status": "empty"
    },
    "general_note": null,
    "distance_km": null,
    "duration_minutes": null
  },
  "action": {
    "action_type": "clarify_address",
    "target_slots": [
      "pickup"
    ],
    "metadata": {
      "type": "ab"
    }
  },
  "qa": null,
  "extracted": [
    {
      "slot_name": "pickup",
      "value": "khách sạn Metropole Hà Nội",
      "source_text": "khách sạn Metropole Hà Nội",
      "metadata": {
        "operation": "replace",
        "raw_full": "khách sạn Metropole Hà Nội"
      }
    }
  ]
}
```

## address_university — lượt 1

Khách: Đón tôi tại cổng Trần Đại Nghĩa Đại học Bách Khoa Hà Nội

Bot: Dạ một là Cổng Trần Đại Nghĩa Đại Học Bách Khoa Hà Nội Phường Bạch Mai; hai là Vinaphone Trần Đại Nghĩa Trần Đại Nghĩa, Phường Bạch Mai. Cả hai đều ở Thành phố Hà Nội. Mình chọn địa điểm một hay hai ạ?

Xử lý: 0.967s; chờ hạn mức: 7.434s; NLU error: None; trạng thái: collecting; bookings: 0

```json
{
  "slots": {
    "pickup": {
      "address_name": null,
      "requested_name": null,
      "input_level": "place",
      "coords_purpose": "service_area_reference",
      "service_area_allowed": false,
      "needs_pickup_detail": false,
      "customer_composed": false,
      "raw": "cổng Trần Đại Nghĩa Đại học Bách Khoa Hà Nội",
      "formatted": null,
      "coords": null,
      "components": {},
      "note": null,
      "place_id": null,
      "gate_id": null,
      "location_precision": "unknown",
      "is_mega_poi": false,
      "default_point_used": false,
      "gate_resolved": false,
      "requires_confirmation": false,
      "clarification_kind": "ab",
      "candidates": [
        {
          "ref_id": "auto:RAkPdi02Z2tyNn0rfHkOfEFNHFoZAQNFCVJcRwcFFwsm2Y33XAMVZxGDj5VDRvby05eVXBUtSgqlnwMN9aCEiMdcRniEg7sBEib2kgAKFXlFCVNCeu6UFXuClvsIDVkfAB5VAlMEVAFTAQ5XClcDCFJSABwVUgdUAxoHAABRH1dacANBQlVeCQ",
          "name": "Cổng Trần Đại Nghĩa Đại Học Bách Khoa Hà Nội",
          "formatted": "Cổng Trần Đại Nghĩa Đại Học Bách Khoa Hà Nội Phường Bạch Mai, Thành phố Hà Nội",
          "components": {
            "detail": null,
            "street": null,
            "ward": "Phường Bạch Mai",
            "province_city": "Thành phố Hà Nội",
            "district": null
          },
          "city": "Thành phố Hà Nội",
          "entry_points": [],
          "distance": 3.6867307145750505,
          "source": "vietmap_v4"
        },
        {
          "ref_id": "auto:RAlSCTMtfAhqIX9SCx0DAww3bFQrbDN5BmonYzd_VgcteWEwYDRzflclBgEWMFsMU11cWlsGDTYT19iKXxChooePx1lFdlEK9s1UCDcQ1IiKCBKmosyOlFxDYwUJ8stMCgJUHFYFUgBXDANSAlQFA1NTAQkcVgdMChkBAQZaGFknVw5eVAteZhTU3JcLGPLy096UWkMsUlrpz1M",
          "name": "Vinaphone Trần Đại Nghĩa",
          "formatted": "Vinaphone Trần Đại Nghĩa Trần Đại Nghĩa, Phường Bạch Mai, Thành phố Hà Nội",
          "components": {
            "detail": null,
            "street": null,
            "ward": "Phường Bạch Mai",
            "province_city": "Thành phố Hà Nội",
            "district": null
          },
          "city": "Thành phố Hà Nội",
          "entry_points": [],
          "distance": 3.8006394782027986,
          "source": "vietmap_v4"
        }
      ],
      "status": "needs_clarification"
    },
    "destination": {
      "address_name": null,
      "requested_name": null,
      "input_level": "place",
      "coords_purpose": "service_area_reference",
      "service_area_allowed": false,
      "needs_pickup_detail": false,
      "customer_composed": false,
      "raw": null,
      "formatted": null,
      "coords": null,
      "components": {},
      "note": null,
      "place_id": null,
      "gate_id": null,
      "location_precision": "unknown",
      "is_mega_poi": false,
      "default_point_used": false,
      "gate_resolved": false,
      "requires_confirmation": false,
      "clarification_kind": null,
      "candidates": [],
      "status": "empty"
    },
    "pickup_time": {
      "value": "now",
      "raw": null,
      "anchored_at": null,
      "status": "extracted"
    },
    "vehicle_type": {
      "value": null,
      "status": "empty"
    },
    "stopovers": [],
    "passengers": {
      "value": null,
      "status": "empty"
    },
    "general_note": null,
    "distance_km": null,
    "duration_minutes": null
  },
  "action": {
    "action_type": "clarify_address",
    "target_slots": [
      "pickup"
    ],
    "metadata": {
      "type": "ab"
    }
  },
  "qa": null,
  "extracted": [
    {
      "slot_name": "pickup",
      "value": "cổng Trần Đại Nghĩa Đại học Bách Khoa Hà Nội",
      "source_text": "cổng Trần Đại Nghĩa Đại học Bách Khoa Hà Nội",
      "metadata": {
        "operation": "replace",
        "raw_full": "cổng Trần Đại Nghĩa Đại học Bách Khoa Hà Nội"
      }
    }
  ]
}
```

## address_apartment — lượt 1

Khách: Đón tôi tại sảnh R1 Royal City, 72A Nguyễn Trãi, Hà Nội

Bot: Dạ một là Nhà Thuốc VinFa Tòa R1 Royal City 72A Nguyễn Trãi; hai là VinMec Royal City 72A Nguyễn Trãi. Cả hai đều ở Phường Thanh Xuân, Thành phố Hà Nội. Mình chọn địa điểm một hay hai ạ?

Xử lý: 1.196s; chờ hạn mức: 8.980s; NLU error: None; trạng thái: collecting; bookings: 0

```json
{
  "slots": {
    "pickup": {
      "address_name": null,
      "requested_name": null,
      "input_level": "place",
      "coords_purpose": "service_area_reference",
      "service_area_allowed": false,
      "needs_pickup_detail": false,
      "customer_composed": false,
      "raw": "sảnh R1 Royal City, 72A Nguyễn Trãi, Hà Nội",
      "formatted": null,
      "coords": null,
      "components": {},
      "note": null,
      "place_id": null,
      "gate_id": null,
      "location_precision": "unknown",
      "is_mega_poi": false,
      "default_point_used": false,
      "gate_resolved": false,
      "requires_confirmation": false,
      "clarification_kind": "ab",
      "candidates": [
        {
          "ref_id": "auto:RAkPYywrDwoVIgRXBRV2dgxSGCQjDyQWf1imkkZhDkWEg6cBEjJcXSUDFWbu1FNCYBwUZ1oaTA5BdQtZSAtSACcVKFcQQdfZtwoVZxGhllsWVANMAh0FBAdWHVJRBlIdAQZeA1YASAhUDgBUBVQFA1NSBQIYXXQDXl5RDgJRbFkvURdU0IvgXEZhFPPGUQ",
          "name": "Nhà Thuốc VinFa Tòa R1 Royal City",
          "formatted": "Nhà Thuốc VinFa Tòa R1 Royal City 72A Nguyễn Trãi, Phường Thanh Xuân, Thành phố Hà Nội",
          "components": {
            "detail": null,
            "street": null,
            "ward": "Phường Thanh Xuân",
            "province_city": "Thành phố Hà Nội",
            "district": null
          },
          "city": "Thành phố Hà Nội",
          "entry_points": [],
          "distance": 4.6406711349903675,
          "source": "vietmap_v4"
        },
        {
          "ref_id": "auto:RAkPYywrDwRpVgdQdhhxBwMiaVNQA1EWZ1kLfwNWRmIKQVcOEidcRxpZAgBsRnwFR1TVjrANDTYT9cFECgJUHFYFUgBSDQVQC1QFA1NWAAkcVgdMChwCBQJaGFRWBlIdAQledAdZFVVeDwQjCSpSRhqDjrdDRmYQ8Y5d",
          "name": "VinMec Royal City",
          "formatted": "VinMec Royal City 72A Nguyễn Trãi, Phường Thanh Xuân, Thành phố Hà Nội",
          "components": {
            "detail": null,
            "street": null,
            "ward": "Phường Thanh Xuân",
            "province_city": "Thành phố Hà Nội",
            "district": null
          },
          "city": "Thành phố Hà Nội",
          "entry_points": [],
          "distance": 4.394390911613488,
          "source": "vietmap_v4"
        }
      ],
      "status": "needs_clarification"
    },
    "destination": {
      "address_name": null,
      "requested_name": null,
      "input_level": "place",
      "coords_purpose": "service_area_reference",
      "service_area_allowed": false,
      "needs_pickup_detail": false,
      "customer_composed": false,
      "raw": null,
      "formatted": null,
      "coords": null,
      "components": {},
      "note": null,
      "place_id": null,
      "gate_id": null,
      "location_precision": "unknown",
      "is_mega_poi": false,
      "default_point_used": false,
      "gate_resolved": false,
      "requires_confirmation": false,
      "clarification_kind": null,
      "candidates": [],
      "status": "empty"
    },
    "pickup_time": {
      "value": "now",
      "raw": null,
      "anchored_at": null,
      "status": "extracted"
    },
    "vehicle_type": {
      "value": null,
      "status": "empty"
    },
    "stopovers": [],
    "passengers": {
      "value": null,
      "status": "empty"
    },
    "general_note": null,
    "distance_km": null,
    "duration_minutes": null
  },
  "action": {
    "action_type": "clarify_address",
    "target_slots": [
      "pickup"
    ],
    "metadata": {
      "type": "ab"
    }
  },
  "qa": null,
  "extracted": [
    {
      "slot_name": "pickup",
      "value": "sảnh R1 Royal City, 72A Nguyễn Trãi, Hà Nội",
      "source_text": "sảnh R1 Royal City, 72A Nguyễn Trãi, Hà Nội",
      "metadata": {
        "operation": "replace",
        "raw_full": "sảnh R1 Royal City, 72A Nguyễn Trãi, Hà Nội"
      }
    }
  ]
}
```

## address_landmark — lượt 1

Khách: Đón tôi tại Lăng Chủ tịch Hồ Chí Minh

Bot: Dạ tổng đài chỉ phục vụ miền Bắc trong bán kính 100 km quanh Nhà Quốc hội. Mình cung cấp địa điểm trong khu vực này, hay muốn chuyển tổng đài viên hỗ trợ ạ?

Xử lý: 0.878s; chờ hạn mức: 8.749s; NLU error: None; trạng thái: collecting; bookings: 0

```json
{
  "slots": {
    "pickup": {
      "address_name": null,
      "requested_name": null,
      "input_level": "place",
      "coords_purpose": "service_area_reference",
      "service_area_allowed": false,
      "needs_pickup_detail": false,
      "customer_composed": false,
      "raw": "Lăng Chủ tịch Hồ Chí Minh",
      "formatted": null,
      "coords": null,
      "components": {},
      "note": null,
      "place_id": null,
      "gate_id": null,
      "location_precision": "unknown",
      "is_mega_poi": false,
      "default_point_used": false,
      "gate_resolved": false,
      "requires_confirmation": false,
      "clarification_kind": "out_of_area",
      "candidates": [],
      "status": "needs_clarification"
    },
    "destination": {
      "address_name": null,
      "requested_name": null,
      "input_level": "place",
      "coords_purpose": "service_area_reference",
      "service_area_allowed": false,
      "needs_pickup_detail": false,
      "customer_composed": false,
      "raw": null,
      "formatted": null,
      "coords": null,
      "components": {},
      "note": null,
      "place_id": null,
      "gate_id": null,
      "location_precision": "unknown",
      "is_mega_poi": false,
      "default_point_used": false,
      "gate_resolved": false,
      "requires_confirmation": false,
      "clarification_kind": null,
      "candidates": [],
      "status": "empty"
    },
    "pickup_time": {
      "value": "now",
      "raw": null,
      "anchored_at": null,
      "status": "extracted"
    },
    "vehicle_type": {
      "value": null,
      "status": "empty"
    },
    "stopovers": [],
    "passengers": {
      "value": null,
      "status": "empty"
    },
    "general_note": null,
    "distance_km": null,
    "duration_minutes": null
  },
  "action": {
    "action_type": "clarify_address",
    "target_slots": [
      "pickup"
    ],
    "metadata": {
      "type": "out_of_area"
    }
  },
  "qa": null,
  "extracted": [
    {
      "slot_name": "pickup",
      "value": "Lăng Chủ tịch Hồ Chí Minh",
      "source_text": "Lăng Chủ tịch Hồ Chí Minh",
      "metadata": {
        "operation": "replace",
        "raw_full": "Lăng Chủ tịch Hồ Chí Minh"
      }
    }
  ]
}
```

## address_market — lượt 1

Khách: Đón tôi tại chợ Đồng Xuân, Hà Nội

Bot: Dạ tại Phường Hoàn Kiếm, Thành phố Hà Nội, mình cho em tên địa điểm hoặc tên đường cụ thể ạ?

Xử lý: 1.095s; chờ hạn mức: 9.050s; NLU error: None; trạng thái: collecting; bookings: 0

```json
{
  "slots": {
    "pickup": {
      "address_name": "",
      "requested_name": "chợ Đồng Xuân",
      "input_level": "place",
      "coords_purpose": "service_area_reference",
      "service_area_allowed": true,
      "needs_pickup_detail": false,
      "customer_composed": false,
      "raw": "chợ Đồng Xuân, Hà Nội",
      "formatted": "Phường Hoàn Kiếm, Thành phố Hà Nội",
      "coords": {
        "lat": 21.028729358000078,
        "lng": 105.85074103500006
      },
      "components": {
        "detail": null,
        "street": null,
        "ward": "Phường Hoàn Kiếm",
        "province_city": "Thành phố Hà Nội",
        "district": null
      },
      "note": null,
      "place_id": "auto:RAkPZCIwcQgeVwVXBxZkXfPTzNn8WAUNeV-mkggVLVmEgokPCV8HAk1SBgoVUQBTARQEBQVTHlZaB1IYHwhRClUGUwBdAAZSAlQDCCUDWUFIXQk",
      "gate_id": null,
      "location_precision": "anchor",
      "is_mega_poi": false,
      "default_point_used": false,
      "gate_resolved": false,
      "requires_confirmation": false,
      "clarification_kind": "need_place",
      "candidates": [],
      "status": "needs_clarification"
    },
    "destination": {
      "address_name": null,
      "requested_name": null,
      "input_level": "place",
      "coords_purpose": "service_area_reference",
      "service_area_allowed": false,
      "needs_pickup_detail": false,
      "customer_composed": false,
      "raw": null,
      "formatted": null,
      "coords": null,
      "components": {},
      "note": null,
      "place_id": null,
      "gate_id": null,
      "location_precision": "unknown",
      "is_mega_poi": false,
      "default_point_used": false,
      "gate_resolved": false,
      "requires_confirmation": false,
      "clarification_kind": null,
      "candidates": [],
      "status": "empty"
    },
    "pickup_time": {
      "value": "now",
      "raw": null,
      "anchored_at": null,
      "status": "extracted"
    },
    "vehicle_type": {
      "value": null,
      "status": "empty"
    },
    "stopovers": [],
    "passengers": {
      "value": null,
      "status": "empty"
    },
    "general_note": null,
    "distance_km": null,
    "duration_minutes": null
  },
  "action": {
    "action_type": "clarify_address",
    "target_slots": [
      "pickup"
    ],
    "metadata": {
      "type": "need_place"
    }
  },
  "qa": null,
  "extracted": [
    {
      "slot_name": "pickup",
      "value": "chợ Đồng Xuân, Hà Nội",
      "source_text": "chợ Đồng Xuân, Hà Nội",
      "metadata": {
        "operation": "replace",
        "raw_full": "chợ Đồng Xuân, Hà Nội"
      }
    }
  ]
}
```

## address_lake — lượt 1

Khách: Đón tôi tại Hồ Gươm

Bot: Dạ một là Hồ Gươm Hà Nội, Phường Tây Hồ; hai là Hồ Gươm Plaza, Phường Cửa Nam. Cả hai đều ở Thành phố Hà Nội. Mình chọn địa điểm một hay hai ạ?

Xử lý: 3.473s; chờ hạn mức: 8.846s; NLU error: None; trạng thái: collecting; bookings: 0

```json
{
  "slots": {
    "pickup": {
      "address_name": null,
      "requested_name": null,
      "input_level": "place",
      "coords_purpose": "service_area_reference",
      "service_area_allowed": false,
      "needs_pickup_detail": false,
      "customer_composed": false,
      "raw": "Hồ Gươm",
      "formatted": null,
      "coords": null,
      "components": {},
      "note": null,
      "place_id": null,
      "gate_id": null,
      "location_precision": "unknown",
      "is_mega_poi": false,
      "default_point_used": false,
      "gate_resolved": false,
      "requires_confirmation": false,
      "clarification_kind": "ab",
      "candidates": [
        {
          "ref_id": "auto:RAlSCTMtfAhqIX9TAB8MA2Q2YTcsbicZdn0pAzwBVXoxaQBbfVdvZlY7eGcWLtPZoQ1z84WljA9BfqGNEX6Eif9cXQtXCRhSB10HAlRQBQIdVgJSARgPBAVWA1pTD1QcBQRVAlYFVgBdA3ADXhdQCFg",
          "name": "Hồ Gươm Hà Nội",
          "formatted": "Hồ Gươm Hà Nội, Phường Tây Hồ, Thành phố Hà Nội",
          "components": {
            "detail": null,
            "street": null,
            "ward": "Phường Tây Hồ",
            "province_city": "Thành phố Hà Nội",
            "district": null
          },
          "city": "Thành phố Hà Nội",
          "entry_points": [],
          "distance": 2.6020641753252294,
          "source": "vietmap_v4"
        },
        {
          "ref_id": "auto:RAlSCTMtfAhkEhxRA05TAV8ZQRIEDw1HCniEifUVIfbV_pcPEjRZUhkDDgkfVxxSABUCDAVTHVFaB1IYHwhRA1AOIFEJS1NZCQ",
          "name": "Hồ Gươm Plaza",
          "formatted": "Hồ Gươm Plaza, Phường Cửa Nam, Thành phố Hà Nội",
          "components": {
            "detail": null,
            "street": null,
            "ward": "Phường Cửa Nam",
            "province_city": "Thành phố Hà Nội",
            "district": null
          },
          "city": "Thành phố Hà Nội",
          "entry_points": [],
          "distance": 1.0538562287652853,
          "source": "vietmap_v4"
        }
      ],
      "status": "needs_clarification"
    },
    "destination": {
      "address_name": null,
      "requested_name": null,
      "input_level": "place",
      "coords_purpose": "service_area_reference",
      "service_area_allowed": false,
      "needs_pickup_detail": false,
      "customer_composed": false,
      "raw": null,
      "formatted": null,
      "coords": null,
      "components": {},
      "note": null,
      "place_id": null,
      "gate_id": null,
      "location_precision": "unknown",
      "is_mega_poi": false,
      "default_point_used": false,
      "gate_resolved": false,
      "requires_confirmation": false,
      "clarification_kind": null,
      "candidates": [],
      "status": "empty"
    },
    "pickup_time": {
      "value": "now",
      "raw": null,
      "anchored_at": null,
      "status": "extracted"
    },
    "vehicle_type": {
      "value": null,
      "status": "empty"
    },
    "stopovers": [],
    "passengers": {
      "value": null,
      "status": "empty"
    },
    "general_note": null,
    "distance_km": null,
    "duration_minutes": null
  },
  "action": {
    "action_type": "clarify_address",
    "target_slots": [
      "pickup"
    ],
    "metadata": {
      "type": "ab"
    }
  },
  "qa": null,
  "extracted": [
    {
      "slot_name": "pickup",
      "value": "Hồ Gươm",
      "source_text": "Hồ Gươm",
      "metadata": {
        "operation": "replace",
        "raw_full": "Hồ Gươm"
      }
    }
  ]
}
```

## address_relative — lượt 1

Khách: Đón tôi tại đối diện cổng Bệnh viện Việt Đức, Hà Nội

Bot: Dạ một là Bác Sĩ Giang Bệnh Viện Việt Đức; hai là Nhà Hàng Bác Sĩ Bệnh Viện Việt Đức. Cả hai đều ở Phường Hoàn Kiếm, Thành phố Hà Nội. Mình chọn địa điểm một hay hai ạ?

Xử lý: 7.037s; chờ hạn mức: 6.468s; NLU error: None; trạng thái: collecting; bookings: 0

```json
{
  "slots": {
    "pickup": {
      "address_name": null,
      "requested_name": null,
      "input_level": "place",
      "coords_purpose": "service_area_reference",
      "service_area_allowed": false,
      "needs_pickup_detail": false,
      "customer_composed": false,
      "raw": "đối diện cổng Bệnh viện Việt Đức, Hà Nội",
      "formatted": null,
      "coords": null,
      "components": {},
      "note": null,
      "place_id": null,
      "gate_id": null,
      "location_precision": "unknown",
      "is_mega_poi": false,
      "default_point_used": false,
      "gate_resolved": false,
      "requires_confirmation": false,
      "clarification_kind": "ab",
      "candidates": [
        {
          "ref_id": "auto:RAlSCTMtfAhkEhxTS0kMWAMQSBMIVVFUCnKmkwUVNfTMGHELUwpSEyGDjrVDDhI0W8yPsltDewuAjeVZEfT1092cBQteCgdMAlYCClZXDgMdUxxaBhoCBgBSFiQAWhFICgs",
          "name": "Bác Sĩ Giang Bệnh Viện Việt Đức",
          "formatted": "Bác Sĩ Giang Bệnh Viện Việt Đức, Phường Hoàn Kiếm, Thành phố Hà Nội",
          "components": {
            "detail": null,
            "street": null,
            "ward": "Phường Hoàn Kiếm",
            "province_city": "Thành phố Hà Nội",
            "district": null
          },
          "city": "Thành phố Hà Nội",
          "entry_points": [],
          "distance": 1.5290558755498447,
          "source": "vietmap_v4"
        },
        {
          "ref_id": "auto:RAlSCTMtfAgfM2M4YXx_Y2dUeiMrADMZCn4N8cYVLvPFVlFCcKeUUEMx8ZsNJNPZtUNcFWMKzNnmWEJ7WNHetRIVoqCEg58BCV8HAk1SBwodXwRQAhUNBAxWFlNRA0wVBQdRBFIAVgFdDQ5ZdAVZQAZZDg",
          "name": "Nhà Hàng Bác Sĩ Bệnh Viện Việt Đức",
          "formatted": "Nhà Hàng Bác Sĩ Bệnh Viện Việt Đức, Phường Hoàn Kiếm, Thành phố Hà Nội",
          "components": {
            "detail": null,
            "street": null,
            "ward": "Phường Hoàn Kiếm",
            "province_city": "Thành phố Hà Nội",
            "district": null
          },
          "city": "Thành phố Hà Nội",
          "entry_points": [],
          "distance": 1.504426350089946,
          "source": "vietmap_v4"
        }
      ],
      "status": "needs_clarification"
    },
    "destination": {
      "address_name": null,
      "requested_name": null,
      "input_level": "place",
      "coords_purpose": "service_area_reference",
      "service_area_allowed": false,
      "needs_pickup_detail": false,
      "customer_composed": false,
      "raw": null,
      "formatted": null,
      "coords": null,
      "components": {},
      "note": null,
      "place_id": null,
      "gate_id": null,
      "location_precision": "unknown",
      "is_mega_poi": false,
      "default_point_used": false,
      "gate_resolved": false,
      "requires_confirmation": false,
      "clarification_kind": null,
      "candidates": [],
      "status": "empty"
    },
    "pickup_time": {
      "value": "now",
      "raw": null,
      "anchored_at": null,
      "status": "extracted"
    },
    "vehicle_type": {
      "value": null,
      "status": "empty"
    },
    "stopovers": [],
    "passengers": {
      "value": null,
      "status": "empty"
    },
    "general_note": null,
    "distance_km": null,
    "duration_minutes": null
  },
  "action": {
    "action_type": "clarify_address",
    "target_slots": [
      "pickup"
    ],
    "metadata": {
      "type": "ab"
    }
  },
  "qa": null,
  "extracted": [
    {
      "slot_name": "pickup",
      "value": "đối diện cổng Bệnh viện Việt Đức, Hà Nội",
      "source_text": "đối diện cổng Bệnh viện Việt Đức, Hà Nội",
      "metadata": {
        "operation": "replace",
        "raw_full": "đối diện cổng Bệnh viện Việt Đức, Hà Nội"
      }
    }
  ]
}
```

## address_bridge — lượt 1

Khách: Đón tôi tại đầu cầu Nhật Tân phía Đông Anh

Bot: Dạ em chưa tìm được địa điểm này. Mình cho em tên địa điểm, xã/phường và tỉnh/thành rõ hơn ạ?

Xử lý: 1.317s; chờ hạn mức: 2.907s; NLU error: None; trạng thái: collecting; bookings: 0

```json
{
  "slots": {
    "pickup": {
      "address_name": null,
      "requested_name": null,
      "input_level": "place",
      "coords_purpose": "service_area_reference",
      "service_area_allowed": false,
      "needs_pickup_detail": false,
      "customer_composed": false,
      "raw": "đầu cầu Nhật Tân phía Đông Anh",
      "formatted": null,
      "coords": null,
      "components": {},
      "note": null,
      "place_id": null,
      "gate_id": null,
      "location_precision": "unknown",
      "is_mega_poi": false,
      "default_point_used": false,
      "gate_resolved": false,
      "requires_confirmation": false,
      "clarification_kind": "not_found",
      "candidates": [],
      "status": "needs_clarification"
    },
    "destination": {
      "address_name": null,
      "requested_name": null,
      "input_level": "place",
      "coords_purpose": "service_area_reference",
      "service_area_allowed": false,
      "needs_pickup_detail": false,
      "customer_composed": false,
      "raw": null,
      "formatted": null,
      "coords": null,
      "components": {},
      "note": null,
      "place_id": null,
      "gate_id": null,
      "location_precision": "unknown",
      "is_mega_poi": false,
      "default_point_used": false,
      "gate_resolved": false,
      "requires_confirmation": false,
      "clarification_kind": null,
      "candidates": [],
      "status": "empty"
    },
    "pickup_time": {
      "value": "now",
      "raw": null,
      "anchored_at": null,
      "status": "extracted"
    },
    "vehicle_type": {
      "value": null,
      "status": "empty"
    },
    "stopovers": [],
    "passengers": {
      "value": null,
      "status": "empty"
    },
    "general_note": null,
    "distance_km": null,
    "duration_minutes": null
  },
  "action": {
    "action_type": "clarify_address",
    "target_slots": [
      "pickup"
    ],
    "metadata": {
      "type": "not_found"
    }
  },
  "qa": null,
  "extracted": [
    {
      "slot_name": "pickup",
      "value": "đầu cầu Nhật Tân phía Đông Anh",
      "source_text": "đầu cầu Nhật Tân phía Đông Anh",
      "metadata": {
        "operation": "replace",
        "raw_full": "đầu cầu Nhật Tân phía Đông Anh"
      }
    }
  ]
}
```

## address_intersection — lượt 1

Khách: Đón tôi tại ngã tư Nguyễn Trãi và Khuất Duy Tiến, Hà Nội

Bot: Dạ một là Phường Hà Đông; hai là Xã Thượng Phúc. Cả hai đều ở Thành phố Hà Nội. Mình chọn địa điểm một hay hai ạ?

Xử lý: 1.221s; chờ hạn mức: 8.635s; NLU error: None; trạng thái: collecting; bookings: 0

```json
{
  "slots": {
    "pickup": {
      "address_name": null,
      "requested_name": null,
      "input_level": "place",
      "coords_purpose": "service_area_reference",
      "service_area_allowed": false,
      "needs_pickup_detail": false,
      "customer_composed": false,
      "raw": "ngã tư Nguyễn Trãi và Khuất Duy Tiến, Hà Nội",
      "formatted": null,
      "coords": null,
      "components": {},
      "note": null,
      "place_id": null,
      "gate_id": null,
      "location_precision": "unknown",
      "is_mega_poi": false,
      "default_point_used": false,
      "gate_resolved": false,
      "requires_confirmation": false,
      "clarification_kind": "ab",
      "candidates": [
        {
          "ref_id": "auto:RAkPZCIwcQgfVwVVAxZkXfPTzNn8WAUNefPFEqKlpYQLXw1ZAFQbCltXAwYaVAtQAh0EBQNUFlNRA0waCQNRBlcDUwBVCAZSBl9zUg8RUAkW",
          "name": "Phường Hà Đông",
          "formatted": "Phường Hà Đông, Thành phố Hà Nội",
          "components": {
            "detail": null,
            "street": null,
            "ward": "Phường Hà Đông",
            "province_city": "Thành phố Hà Nội",
            "district": null
          },
          "city": "Thành phố Hà Nội",
          "entry_points": [],
          "distance": 8.319454678763325,
          "source": "vietmap_v4"
        },
        {
          "ref_id": "auto:RAkPZCIwcQgfVABaARZs9pZDeQqnhoOWkl4CEjZdpYoGAw1QAkoNB1FbBgQcXgNSAh0EBwJYHFJUGFoYAgRRAVYAVwBVCAZUCSJUXxAHDgk",
          "name": "Xã Thượng Phúc",
          "formatted": "Xã Thượng Phúc, Thành phố Hà Nội",
          "components": {
            "detail": null,
            "street": null,
            "ward": "Xã Thượng Phúc",
            "province_city": "Thành phố Hà Nội",
            "district": null
          },
          "city": "Thành phố Hà Nội",
          "entry_points": [],
          "distance": 21.706610323965393,
          "source": "vietmap_v4"
        }
      ],
      "status": "needs_clarification"
    },
    "destination": {
      "address_name": null,
      "requested_name": null,
      "input_level": "place",
      "coords_purpose": "service_area_reference",
      "service_area_allowed": false,
      "needs_pickup_detail": false,
      "customer_composed": false,
      "raw": null,
      "formatted": null,
      "coords": null,
      "components": {},
      "note": null,
      "place_id": null,
      "gate_id": null,
      "location_precision": "unknown",
      "is_mega_poi": false,
      "default_point_used": false,
      "gate_resolved": false,
      "requires_confirmation": false,
      "clarification_kind": null,
      "candidates": [],
      "status": "empty"
    },
    "pickup_time": {
      "value": "now",
      "raw": null,
      "anchored_at": null,
      "status": "extracted"
    },
    "vehicle_type": {
      "value": null,
      "status": "empty"
    },
    "stopovers": [],
    "passengers": {
      "value": null,
      "status": "empty"
    },
    "general_note": null,
    "distance_km": null,
    "duration_minutes": null
  },
  "action": {
    "action_type": "clarify_address",
    "target_slots": [
      "pickup"
    ],
    "metadata": {
      "type": "ab"
    }
  },
  "qa": null,
  "extracted": [
    {
      "slot_name": "pickup",
      "value": "ngã tư Nguyễn Trãi và Khuất Duy Tiến, Hà Nội",
      "source_text": "ngã tư Nguyễn Trãi và Khuất Duy Tiến, Hà Nội",
      "metadata": {
        "operation": "replace",
        "raw_full": "ngã tư Nguyễn Trãi và Khuất Duy Tiến, Hà Nội"
      }
    }
  ]
}
```

## address_highway — lượt 1

Khách: Đón tôi tại km 23 quốc lộ 5, Hưng Yên

Bot: Dạ một là 23 Quốc Lộ 5, Xã Như Quỳnh; hai là 23 Quốc Lộ 37, Xã Thái Thụy. Cả hai đều ở Tỉnh Hưng Yên. Mình chọn địa điểm một hay hai ạ?

Xử lý: 1.171s; chờ hạn mức: 8.720s; NLU error: None; trạng thái: collecting; bookings: 0

```json
{
  "slots": {
    "pickup": {
      "address_name": null,
      "requested_name": null,
      "input_level": "place",
      "coords_purpose": "service_area_reference",
      "service_area_allowed": false,
      "needs_pickup_detail": false,
      "customer_composed": false,
      "raw": "km 23 quốc lộ 5, Hưng Yên",
      "formatted": null,
      "coords": null,
      "components": {},
      "note": null,
      "place_id": null,
      "gate_id": null,
      "location_precision": "unknown",
      "is_mega_poi": false,
      "default_point_used": false,
      "gate_resolved": false,
      "requires_confirmation": false,
      "clarification_kind": "ab",
      "candidates": [
        {
          "ref_id": "auto:RAldCSImcWBoNWFYAkwHUwQHHwFMAQRJAh1RUQJTS1JQCwJPBAUNV1IGDQsfAlZaCR8HFWQWzNnwVUJh0Iv8ElMOXQJVFg9aA1YEC1pZBAIYSAtaBx0ABARYawMNRQcWAwNeYxPU3aEGGHqDif0VBg",
          "name": "23 Quốc Lộ 5",
          "formatted": "23 Quốc Lộ 5, Xã Như Quỳnh, Tỉnh Hưng Yên",
          "components": {
            "detail": null,
            "street": null,
            "ward": "Xã Như Quỳnh",
            "province_city": "Tỉnh Hưng Yên",
            "district": null
          },
          "city": "Tỉnh Hưng Yên",
          "entry_points": [],
          "distance": 17.572636681978583,
          "source": "vietmap_v4"
        },
        {
          "ref_id": "auto:RAldCSImcWBoNWFYC2gBd3NUHSEjAFYaCAhWAV0HVRA0TdfZowcVf4LZrBIeUQlZAB0aAANQGVNWDloZBQJSClMOVwBTFgNUBFUEBFdaBAoeUAFbCWtVWUYGFlBSDTNY0Iv0UUZ5h4v8GAVV",
          "name": "23 Quốc Lộ 37",
          "formatted": "23 Quốc Lộ 37, Xã Thái Thụy, Tỉnh Hưng Yên",
          "components": {
            "detail": null,
            "street": null,
            "ward": "Xã Thái Thụy",
            "province_city": "Tỉnh Hưng Yên",
            "district": null
          },
          "city": "Tỉnh Hưng Yên",
          "entry_points": [],
          "distance": 96.77839790878218,
          "source": "vietmap_v4"
        }
      ],
      "status": "needs_clarification"
    },
    "destination": {
      "address_name": null,
      "requested_name": null,
      "input_level": "place",
      "coords_purpose": "service_area_reference",
      "service_area_allowed": false,
      "needs_pickup_detail": false,
      "customer_composed": false,
      "raw": null,
      "formatted": null,
      "coords": null,
      "components": {},
      "note": null,
      "place_id": null,
      "gate_id": null,
      "location_precision": "unknown",
      "is_mega_poi": false,
      "default_point_used": false,
      "gate_resolved": false,
      "requires_confirmation": false,
      "clarification_kind": null,
      "candidates": [],
      "status": "empty"
    },
    "pickup_time": {
      "value": "now",
      "raw": null,
      "anchored_at": null,
      "status": "extracted"
    },
    "vehicle_type": {
      "value": null,
      "status": "empty"
    },
    "stopovers": [],
    "passengers": {
      "value": null,
      "status": "empty"
    },
    "general_note": null,
    "distance_km": null,
    "duration_minutes": null
  },
  "action": {
    "action_type": "clarify_address",
    "target_slots": [
      "pickup"
    ],
    "metadata": {
      "type": "ab"
    }
  },
  "qa": null,
  "extracted": [
    {
      "slot_name": "pickup",
      "value": "km 23 quốc lộ 5, Hưng Yên",
      "source_text": "km 23 quốc lộ 5, Hưng Yên",
      "metadata": {
        "operation": "replace",
        "raw_full": "km 23 quốc lộ 5, Hưng Yên"
      }
    }
  ]
}
```

## address_religious — lượt 1

Khách: Đón tôi tại chùa Trấn Quốc, Hà Nội

Bot: Dạ một là Chùa Trấn Quốc - Thanh Niên, Phường Ba Đình; hai là Sữa Chua Trân Châu Hannu, Phường Ngọc Hà. Cả hai đều ở Thành phố Hà Nội. Mình chọn địa điểm một hay hai ạ?

Xử lý: 1.493s; chờ hạn mức: 8.692s; NLU error: None; trạng thái: collecting; bookings: 0

```json
{
  "slots": {
    "pickup": {
      "address_name": null,
      "requested_name": null,
      "input_level": "place",
      "coords_purpose": "service_area_reference",
      "service_area_allowed": false,
      "needs_pickup_detail": false,
      "customer_composed": false,
      "raw": "chùa Trấn Quốc, Hà Nội",
      "formatted": null,
      "coords": null,
      "components": {},
      "note": null,
      "place_id": null,
      "gate_id": null,
      "location_precision": "unknown",
      "is_mega_poi": false,
      "default_point_used": false,
      "gate_resolved": false,
      "requires_confirmation": false,
      "clarification_kind": "ab",
      "candidates": [
        {
          "ref_id": "auto:RAlSCTMtfAgfXgtRBkhVDBhXTFtTG1YVVAdIC18EVR1XDgFRUwYAVlMDUQYWJVqhi0wUYUeCl8cPFjNY0Iv0UUYYRmQNWVgKEipc8MkMDgkfVxxSBhoNBgRUFlNRA0wVAgdTBVMMXXYEVEUHCV8",
          "name": "Chùa Trấn Quốc - Thanh Niên",
          "formatted": "Chùa Trấn Quốc - Thanh Niên, Phường Ba Đình, Thành phố Hà Nội",
          "components": {
            "detail": null,
            "street": null,
            "ward": "Phường Ba Đình",
            "province_city": "Thành phố Hà Nội",
            "district": null
          },
          "city": "Thành phố Hà Nội",
          "entry_points": [],
          "distance": 1.1929300280210684,
          "source": "vietmap_v4"
        },
        {
          "ref_id": "auto:RAlSCTMtfAhPXlNRUBkNAhhTSwdYG1YbAVVIUAcEVh0EAQNRAVZXB1FRBVYWNdPZnUwUdl0WTEI1RKGPXxAmWqWXExAtWVgMR18OAVJMBQEZUQRbBBYFBQBNFVBWDlIUBgsjUwpGAwte",
          "name": "Sữa Chua Trân Châu Hannu",
          "formatted": "Sữa Chua Trân Châu Hannu, Phường Ngọc Hà, Thành phố Hà Nội",
          "components": {
            "detail": null,
            "street": null,
            "ward": "Phường Ngọc Hà",
            "province_city": "Thành phố Hà Nội",
            "district": null
          },
          "city": "Thành phố Hà Nội",
          "entry_points": [],
          "distance": 1.1129986072065434,
          "source": "vietmap_v4"
        }
      ],
      "status": "needs_clarification"
    },
    "destination": {
      "address_name": null,
      "requested_name": null,
      "input_level": "place",
      "coords_purpose": "service_area_reference",
      "service_area_allowed": false,
      "needs_pickup_detail": false,
      "customer_composed": false,
      "raw": null,
      "formatted": null,
      "coords": null,
      "components": {},
      "note": null,
      "place_id": null,
      "gate_id": null,
      "location_precision": "unknown",
      "is_mega_poi": false,
      "default_point_used": false,
      "gate_resolved": false,
      "requires_confirmation": false,
      "clarification_kind": null,
      "candidates": [],
      "status": "empty"
    },
    "pickup_time": {
      "value": "now",
      "raw": null,
      "anchored_at": null,
      "status": "extracted"
    },
    "vehicle_type": {
      "value": null,
      "status": "empty"
    },
    "stopovers": [],
    "passengers": {
      "value": null,
      "status": "empty"
    },
    "general_note": null,
    "distance_km": null,
    "duration_minutes": null
  },
  "action": {
    "action_type": "clarify_address",
    "target_slots": [
      "pickup"
    ],
    "metadata": {
      "type": "ab"
    }
  },
  "qa": null,
  "extracted": [
    {
      "slot_name": "pickup",
      "value": "chùa Trấn Quốc, Hà Nội",
      "source_text": "chùa Trấn Quốc, Hà Nội",
      "metadata": {
        "operation": "replace",
        "raw_full": "chùa Trấn Quốc, Hà Nội"
      }
    }
  ]
}
```

## address_cemetery — lượt 1

Khách: Đón tôi tại nghĩa trang Mai Dịch, Hà Nội

Bot: Dạ một là Nghĩa Trang Mai Dịch Phường Phú Diễn; hai là Nghĩa Trang Mai Dịch-Cổng Chính Phường Phú Diễn. Cả hai đều ở Thành phố Hà Nội. Mình chọn địa điểm một hay hai ạ?

Xử lý: 1.020s; chờ hạn mức: 8.389s; NLU error: None; trạng thái: collecting; bookings: 0

```json
{
  "slots": {
    "pickup": {
      "address_name": null,
      "requested_name": null,
      "input_level": "place",
      "coords_purpose": "service_area_reference",
      "service_area_allowed": false,
      "needs_pickup_detail": false,
      "customer_composed": false,
      "raw": "nghĩa trang Mai Dịch, Hà Nội",
      "formatted": null,
      "coords": null,
      "components": {},
      "note": null,
      "place_id": null,
      "gate_id": null,
      "location_precision": "unknown",
      "is_mega_poi": false,
      "default_point_used": false,
      "gate_resolved": false,
      "requires_confirmation": false,
      "clarification_kind": "ab",
      "candidates": [
        {
          "ref_id": "auto:RAkPYywrDwYaXwdRdx91cQUnb1RVB1oWf1cN9s9URmQXWVgFEilUWkMm1ImmBVpZCR8FGwVQFFBUAlEUAQBVAlYAVQtUCANMBVIMBVRSBwscVgJSAhoPc1QPXgdaDQ",
          "name": "Nghĩa Trang Mai Dịch",
          "formatted": "Nghĩa Trang Mai Dịch Phường Phú Diễn, Thành phố Hà Nội",
          "components": {
            "detail": null,
            "street": null,
            "ward": "Phường Phú Diễn",
            "province_city": "Thành phố Hà Nội",
            "district": null
          },
          "city": "Thành phố Hà Nội",
          "entry_points": [],
          "distance": 7.556370156793513,
          "source": "vietmap_v4"
        },
        {
          "ref_id": "auto:RAlSCTMtfAhkEhxTWhQAXgcaVFMFV1ZECn4CWqKcBxAxSlcMVUR4UgpCcdOW7VEKH27VjqANSkIiXqGAX1heCVQESABWAQRXBFcGB1RbAwoWVwJXHBoCDANTHlRVA1IeCQsjUwpGAwte",
          "name": "Nghĩa Trang Mai Dịch-Cổng Chính",
          "formatted": "Nghĩa Trang Mai Dịch-Cổng Chính Phường Phú Diễn, Thành phố Hà Nội",
          "components": {
            "detail": null,
            "street": null,
            "ward": "Phường Phú Diễn",
            "province_city": "Thành phố Hà Nội",
            "district": null
          },
          "city": "Thành phố Hà Nội",
          "entry_points": [],
          "distance": 7.563794474527017,
          "source": "vietmap_v4"
        }
      ],
      "status": "needs_clarification"
    },
    "destination": {
      "address_name": null,
      "requested_name": null,
      "input_level": "place",
      "coords_purpose": "service_area_reference",
      "service_area_allowed": false,
      "needs_pickup_detail": false,
      "customer_composed": false,
      "raw": null,
      "formatted": null,
      "coords": null,
      "components": {},
      "note": null,
      "place_id": null,
      "gate_id": null,
      "location_precision": "unknown",
      "is_mega_poi": false,
      "default_point_used": false,
      "gate_resolved": false,
      "requires_confirmation": false,
      "clarification_kind": null,
      "candidates": [],
      "status": "empty"
    },
    "pickup_time": {
      "value": "now",
      "raw": null,
      "anchored_at": null,
      "status": "extracted"
    },
    "vehicle_type": {
      "value": null,
      "status": "empty"
    },
    "stopovers": [],
    "passengers": {
      "value": null,
      "status": "empty"
    },
    "general_note": null,
    "distance_km": null,
    "duration_minutes": null
  },
  "action": {
    "action_type": "clarify_address",
    "target_slots": [
      "pickup"
    ],
    "metadata": {
      "type": "ab"
    }
  },
  "qa": null,
  "extracted": [
    {
      "slot_name": "pickup",
      "value": "nghĩa trang Mai Dịch, Hà Nội",
      "source_text": "nghĩa trang Mai Dịch, Hà Nội",
      "metadata": {
        "operation": "replace",
        "raw_full": "nghĩa trang Mai Dịch, Hà Nội"
      }
    }
  ]
}
```

## address_tourist — lượt 1

Khách: Đón tôi tại làng cổ Đường Lâm, Hà Nội

Bot: Dạ có phải mình muốn đón tại Làng Cổ Đường Lâm, Phường Sơn Tây, Thành phố Hà Nội không ạ?

Xử lý: 1.523s; chờ hạn mức: 8.819s; NLU error: None; trạng thái: collecting; bookings: 0

```json
{
  "slots": {
    "pickup": {
      "address_name": "Làng Cổ Đường Lâm",
      "requested_name": "làng cổ Đường Lâm",
      "input_level": "place",
      "coords_purpose": "service_area_reference",
      "service_area_allowed": true,
      "needs_pickup_detail": false,
      "customer_composed": false,
      "raw": "làng cổ Đường Lâm, Hà Nội",
      "formatted": "Làng Cổ Đường Lâm, Phường Sơn Tây, Thành phố Hà Nội",
      "coords": {
        "lat": 21.15794819900003,
        "lng": 105.47184235300006
      },
      "components": {
        "detail": null,
        "street": null,
        "ward": "Phường Sơn Tây",
        "province_city": "Thành phố Hà Nội",
        "district": null
      },
      "note": null,
      "place_id": "auto:RAkPZSoueXNqIwhSBB0McHNTbCZRdCMYcAZcCSr2xl4CGHWDifEV9_OkhdOW-1wFEmH3l1hYFlBQGFMYBglRClcMXwBVCAZRCVUFBk1WAgMVUgBRBx4EBQVTG1knVw5eVAte",
      "gate_id": null,
      "location_precision": "anchor",
      "is_mega_poi": false,
      "default_point_used": false,
      "gate_resolved": false,
      "requires_confirmation": true,
      "clarification_kind": null,
      "candidates": [],
      "status": "extracted"
    },
    "destination": {
      "address_name": null,
      "requested_name": null,
      "input_level": "place",
      "coords_purpose": "service_area_reference",
      "service_area_allowed": false,
      "needs_pickup_detail": false,
      "customer_composed": false,
      "raw": null,
      "formatted": null,
      "coords": null,
      "components": {},
      "note": null,
      "place_id": null,
      "gate_id": null,
      "location_precision": "unknown",
      "is_mega_poi": false,
      "default_point_used": false,
      "gate_resolved": false,
      "requires_confirmation": false,
      "clarification_kind": null,
      "candidates": [],
      "status": "empty"
    },
    "pickup_time": {
      "value": "now",
      "raw": null,
      "anchored_at": null,
      "status": "extracted"
    },
    "vehicle_type": {
      "value": null,
      "status": "empty"
    },
    "stopovers": [],
    "passengers": {
      "value": null,
      "status": "empty"
    },
    "general_note": null,
    "distance_km": null,
    "duration_minutes": null
  },
  "action": {
    "action_type": "confirm_slots",
    "target_slots": [
      "pickup"
    ],
    "metadata": {
      "type": "proposed_address"
    }
  },
  "qa": null,
  "extracted": [
    {
      "slot_name": "pickup",
      "value": "làng cổ Đường Lâm, Hà Nội",
      "source_text": "làng cổ Đường Lâm, Hà Nội",
      "metadata": {
        "operation": "replace",
        "raw_full": "làng cổ Đường Lâm, Hà Nội"
      }
    }
  ]
}
```

## address_near_radius — lượt 1

Khách: Đón tôi tại Tam Đảo, Vĩnh Phúc

Bot: Dạ một là Xã Tam Đảo; hai là Homestay Biển Mây Xã Tam Dương Bắc. Cả hai đều ở Tỉnh Phú Thọ. Mình chọn địa điểm một hay hai ạ?

Xử lý: 2.221s; chờ hạn mức: 8.427s; NLU error: None; trạng thái: collecting; bookings: 0

```json
{
  "slots": {
    "pickup": {
      "address_name": null,
      "requested_name": null,
      "input_level": "place",
      "coords_purpose": "service_area_reference",
      "service_area_allowed": false,
      "needs_pickup_detail": false,
      "customer_composed": false,
      "raw": "Tam Đảo, Vĩnh Phúc",
      "formatted": null,
      "coords": null,
      "components": {},
      "note": null,
      "place_id": null,
      "gate_id": null,
      "location_precision": "unknown",
      "is_mega_poi": false,
      "default_point_used": false,
      "gate_resolved": false,
      "requires_confirmation": false,
      "clarification_kind": "ab",
      "candidates": [
        {
          "ref_id": "auto:RAkPZCIwcQgcUwtSBRZs9pZDeQMMFqa90IrGXV0OVAFLDANWC1EFAFBSBQIdVgFZAx0BGwNXGVRVA1QUAQBVAlYDXXYEVEUHCV8",
          "name": "Xã Tam Đảo",
          "formatted": "Xã Tam Đảo, Tỉnh Phú Thọ",
          "components": {
            "detail": null,
            "street": null,
            "ward": "Xã Tam Đảo",
            "province_city": "Tỉnh Phú Thọ",
            "district": null
          },
          "city": "Tỉnh Phú Thọ",
          "entry_points": [],
          "distance": 51.232983016878954,
          "source": "vietmap_v4"
        },
        {
          "ref_id": "auto:RAlSCTMtfAhIBwFSBhkEUBgHTlJUG1ZJBwFIC1ACXh0DDANTBQYGAFJVAQsWLl0PV15AVExDbwuAjeFDEX2mkB8OXQJUFgJXA1cHBltZBAIYSARRBhkNDQxYawMNRQcWCg",
          "name": "Homestay Biển Mây",
          "formatted": "Homestay Biển Mây Xã Tam Dương Bắc, Tỉnh Phú Thọ",
          "components": {
            "detail": null,
            "street": null,
            "ward": "Xã Tam Dương Bắc",
            "province_city": "Tỉnh Phú Thọ",
            "district": null
          },
          "city": "Tỉnh Phú Thọ",
          "entry_points": [],
          "distance": 51.35404788989439,
          "source": "vietmap_v4"
        }
      ],
      "status": "needs_clarification"
    },
    "destination": {
      "address_name": null,
      "requested_name": null,
      "input_level": "place",
      "coords_purpose": "service_area_reference",
      "service_area_allowed": false,
      "needs_pickup_detail": false,
      "customer_composed": false,
      "raw": null,
      "formatted": null,
      "coords": null,
      "components": {},
      "note": null,
      "place_id": null,
      "gate_id": null,
      "location_precision": "unknown",
      "is_mega_poi": false,
      "default_point_used": false,
      "gate_resolved": false,
      "requires_confirmation": false,
      "clarification_kind": null,
      "candidates": [],
      "status": "empty"
    },
    "pickup_time": {
      "value": "now",
      "raw": null,
      "anchored_at": null,
      "status": "extracted"
    },
    "vehicle_type": {
      "value": null,
      "status": "empty"
    },
    "stopovers": [],
    "passengers": {
      "value": null,
      "status": "empty"
    },
    "general_note": null,
    "distance_km": null,
    "duration_minutes": null
  },
  "action": {
    "action_type": "clarify_address",
    "target_slots": [
      "pickup"
    ],
    "metadata": {
      "type": "ab"
    }
  },
  "qa": null,
  "extracted": [
    {
      "slot_name": "pickup",
      "value": "Tam Đảo, Vĩnh Phúc",
      "source_text": "Tam Đảo, Vĩnh Phúc",
      "metadata": {
        "operation": "replace",
        "raw_full": "Tam Đảo, Vĩnh Phúc"
      }
    }
  ]
}
```

## address_far_north — lượt 1

Khách: Đón tôi tại Hạ Long, Quảng Ninh

Bot: Dạ em chưa tìm được địa điểm này. Mình cho em tên địa điểm, xã/phường và tỉnh/thành rõ hơn ạ?

Xử lý: 1.460s; chờ hạn mức: 7.728s; NLU error: None; trạng thái: collecting; bookings: 0

```json
{
  "slots": {
    "pickup": {
      "address_name": null,
      "requested_name": null,
      "input_level": "place",
      "coords_purpose": "service_area_reference",
      "service_area_allowed": false,
      "needs_pickup_detail": false,
      "customer_composed": false,
      "raw": "Hạ Long, Quảng Ninh",
      "formatted": null,
      "coords": null,
      "components": {},
      "note": null,
      "place_id": null,
      "gate_id": null,
      "location_precision": "unknown",
      "is_mega_poi": false,
      "default_point_used": false,
      "gate_resolved": false,
      "requires_confirmation": false,
      "clarification_kind": "not_found",
      "candidates": [],
      "status": "needs_clarification"
    },
    "destination": {
      "address_name": null,
      "requested_name": null,
      "input_level": "place",
      "coords_purpose": "service_area_reference",
      "service_area_allowed": false,
      "needs_pickup_detail": false,
      "customer_composed": false,
      "raw": null,
      "formatted": null,
      "coords": null,
      "components": {},
      "note": null,
      "place_id": null,
      "gate_id": null,
      "location_precision": "unknown",
      "is_mega_poi": false,
      "default_point_used": false,
      "gate_resolved": false,
      "requires_confirmation": false,
      "clarification_kind": null,
      "candidates": [],
      "status": "empty"
    },
    "pickup_time": {
      "value": "now",
      "raw": null,
      "anchored_at": null,
      "status": "extracted"
    },
    "vehicle_type": {
      "value": null,
      "status": "empty"
    },
    "stopovers": [],
    "passengers": {
      "value": null,
      "status": "empty"
    },
    "general_note": null,
    "distance_km": null,
    "duration_minutes": null
  },
  "action": {
    "action_type": "clarify_address",
    "target_slots": [
      "pickup"
    ],
    "metadata": {
      "type": "not_found"
    }
  },
  "qa": null,
  "extracted": [
    {
      "slot_name": "pickup",
      "value": "Hạ Long, Quảng Ninh",
      "source_text": "Hạ Long, Quảng Ninh",
      "metadata": {
        "operation": "replace",
        "raw_full": "Hạ Long, Quảng Ninh"
      }
    }
  ]
}
```

## address_south — lượt 1

Khách: Đón tôi tại Vincom Thủ Đức, Thành phố Hồ Chí Minh

Bot: Dạ tổng đài chỉ phục vụ miền Bắc trong bán kính 100 km quanh Nhà Quốc hội. Mình cung cấp địa điểm trong khu vực này, hay muốn chuyển tổng đài viên hỗ trợ ạ?

Xử lý: 2.441s; chờ hạn mức: 8.486s; NLU error: None; trạng thái: collecting; bookings: 0

```json
{
  "slots": {
    "pickup": {
      "address_name": null,
      "requested_name": null,
      "input_level": "place",
      "coords_purpose": "service_area_reference",
      "service_area_allowed": false,
      "needs_pickup_detail": false,
      "customer_composed": false,
      "raw": "Vincom Thủ Đức, Thành phố Hồ Chí Minh",
      "formatted": null,
      "coords": null,
      "components": {},
      "note": null,
      "place_id": null,
      "gate_id": null,
      "location_precision": "unknown",
      "is_mega_poi": false,
      "default_point_used": false,
      "gate_resolved": false,
      "requires_confirmation": false,
      "clarification_kind": "out_of_area",
      "candidates": [],
      "status": "needs_clarification"
    },
    "destination": {
      "address_name": null,
      "requested_name": null,
      "input_level": "place",
      "coords_purpose": "service_area_reference",
      "service_area_allowed": false,
      "needs_pickup_detail": false,
      "customer_composed": false,
      "raw": null,
      "formatted": null,
      "coords": null,
      "components": {},
      "note": null,
      "place_id": null,
      "gate_id": null,
      "location_precision": "unknown",
      "is_mega_poi": false,
      "default_point_used": false,
      "gate_resolved": false,
      "requires_confirmation": false,
      "clarification_kind": null,
      "candidates": [],
      "status": "empty"
    },
    "pickup_time": {
      "value": "now",
      "raw": null,
      "anchored_at": null,
      "status": "extracted"
    },
    "vehicle_type": {
      "value": null,
      "status": "empty"
    },
    "stopovers": [],
    "passengers": {
      "value": null,
      "status": "empty"
    },
    "general_note": null,
    "distance_km": null,
    "duration_minutes": null
  },
  "action": {
    "action_type": "clarify_address",
    "target_slots": [
      "pickup"
    ],
    "metadata": {
      "type": "out_of_area"
    }
  },
  "qa": null,
  "extracted": [
    {
      "slot_name": "pickup",
      "value": "Vincom Thủ Đức, Thành phố Hồ Chí Minh",
      "source_text": "Vincom Thủ Đức, Thành phố Hồ Chí Minh",
      "metadata": {
        "operation": "replace",
        "raw_full": "Vincom Thủ Đức, Thành phố Hồ Chí Minh"
      }
    }
  ]
}
```

## address_foreign — lượt 1

Khách: Đón tôi tại sân bay Changi, Singapore

Bot: Dạ một là Khách Sạn Bay, Phường Ba Đình; hai là Hải Sản Bay, Phường Nghĩa Đô. Cả hai đều ở Thành phố Hà Nội. Mình chọn địa điểm một hay hai ạ?

Xử lý: 2.371s; chờ hạn mức: 7.504s; NLU error: None; trạng thái: collecting; bookings: 0

```json
{
  "slots": {
    "pickup": {
      "address_name": null,
      "requested_name": null,
      "input_level": "place",
      "coords_purpose": "service_area_reference",
      "service_area_allowed": false,
      "needs_pickup_detail": false,
      "customer_composed": false,
      "raw": "sân bay Changi, Singapore",
      "formatted": null,
      "coords": null,
      "components": {},
      "note": null,
      "place_id": null,
      "gate_id": null,
      "location_precision": "unknown",
      "is_mega_poi": false,
      "default_point_used": false,
      "gate_resolved": false,
      "requires_confirmation": false,
      "clarification_kind": "ab",
      "candidates": [
        {
          "ref_id": "auto:RAlSCTMtfAhkEhxQCxxHRVwBRhNRRg1UCnsN8cdWDhA22YzDXER3UhpZDgAcSAJWAxQNBQxQH1JXBVUWAABQHF4BUAlRCQJXBVIDBVgkVF5eAwlZ",
          "name": "Khách Sạn Bay",
          "formatted": "Khách Sạn Bay, Phường Ba Đình, Thành phố Hà Nội",
          "components": {
            "detail": null,
            "street": null,
            "ward": "Phường Ba Đình",
            "province_city": "Thành phố Hà Nội",
            "district": null
          },
          "city": "Thành phố Hà Nội",
          "entry_points": [],
          "distance": 1.1779279392021043,
          "source": "vietmap_v4"
        },
        {
          "ref_id": "auto:RAlSCTMtfAhiUXAkcGcMe3RQHjYnZVIYCniEiMVcRmOEgpUMEiZUSlhZBwMDVgFUBxQEAwZXGlBYBFkcAQVLClYGUARUCgRbClINCCUDWUFIXQk",
          "name": "Hải Sản Bay",
          "formatted": "Hải Sản Bay, Phường Nghĩa Đô, Thành phố Hà Nội",
          "components": {
            "detail": null,
            "street": null,
            "ward": "Phường Nghĩa Đô",
            "province_city": "Thành phố Hà Nội",
            "district": null
          },
          "city": "Thành phố Hà Nội",
          "entry_points": [],
          "distance": 3.7708930474576103,
          "source": "vietmap_v4"
        }
      ],
      "status": "needs_clarification"
    },
    "destination": {
      "address_name": null,
      "requested_name": null,
      "input_level": "place",
      "coords_purpose": "service_area_reference",
      "service_area_allowed": false,
      "needs_pickup_detail": false,
      "customer_composed": false,
      "raw": null,
      "formatted": null,
      "coords": null,
      "components": {},
      "note": null,
      "place_id": null,
      "gate_id": null,
      "location_precision": "unknown",
      "is_mega_poi": false,
      "default_point_used": false,
      "gate_resolved": false,
      "requires_confirmation": false,
      "clarification_kind": null,
      "candidates": [],
      "status": "empty"
    },
    "pickup_time": {
      "value": "now",
      "raw": null,
      "anchored_at": null,
      "status": "extracted"
    },
    "vehicle_type": {
      "value": null,
      "status": "empty"
    },
    "stopovers": [],
    "passengers": {
      "value": null,
      "status": "empty"
    },
    "general_note": null,
    "distance_km": null,
    "duration_minutes": null
  },
  "action": {
    "action_type": "clarify_address",
    "target_slots": [
      "pickup"
    ],
    "metadata": {
      "type": "ab"
    }
  },
  "qa": null,
  "extracted": [
    {
      "slot_name": "pickup",
      "value": "sân bay Changi, Singapore",
      "source_text": "sân bay Changi, Singapore",
      "metadata": {
        "operation": "replace",
        "raw_full": "sân bay Changi, Singapore"
      }
    }
  ]
}
```

## address_fake — lượt 1

Khách: Đón tôi tại số 999999 đường Không Tồn Tại XYZ, Hà Nội

Bot: Dạ một là Trung Tâm Sửa Oto Tôn Tài, Phường Đông Ngạc; hai là Công Ty TNHH Giao Nhận Vận Tải Đường Biển & Đường Không Việt Nam, Phường Kim Liên. Cả hai đều ở Thành phố Hà Nội. Mình chọn địa điểm một hay hai ạ?

Xử lý: 2.340s; chờ hạn mức: 7.573s; NLU error: None; trạng thái: collecting; bookings: 0

```json
{
  "slots": {
    "pickup": {
      "address_name": null,
      "requested_name": null,
      "input_level": "place",
      "coords_purpose": "service_area_reference",
      "service_area_allowed": false,
      "needs_pickup_detail": false,
      "customer_composed": false,
      "raw": "số 999999 đường Không Tồn Tại XYZ, Hà Nội",
      "formatted": null,
      "coords": null,
      "components": {},
      "note": null,
      "place_id": null,
      "gate_id": null,
      "location_precision": "unknown",
      "is_mega_poi": false,
      "default_point_used": false,
      "gate_resolved": false,
      "requires_confirmation": false,
      "clarification_kind": "ab",
      "candidates": [
        {
          "ref_id": "auto:RAlSCTMtfAhPVFRQAEkDVBhRHVFSG1YZBgZIC1VQUB0AAAVXAQUGVgFbVAoWMkAXXEoUYfbBQEIy19mAUBAqRgkVMvPRVhY28cRcCFhQBBwdXgFUBhsBDgRTGExWAVcaAgsjUwpGAwte",
          "name": "Trung Tâm Sửa Oto Tôn Tài",
          "formatted": "Trung Tâm Sửa Oto Tôn Tài, Phường Đông Ngạc, Thành phố Hà Nội",
          "components": {
            "detail": null,
            "street": null,
            "ward": "Phường Đông Ngạc",
            "province_city": "Thành phố Hà Nội",
            "district": null
          },
          "city": "Thành phố Hà Nội",
          "entry_points": [],
          "distance": 8.604385128366308,
          "source": "vietmap_v4"
        },
        {
          "ref_id": "auto:RAlSCTMtfAhqIX9TABwAAQUndVArDy4YcHwwdil2LWlSaXpXay0MCyozfnQWJfHWXEoUYUxDeSwpfkJqWFEKEihdh4rIVhY0096YXUM21IiODxKmouuE1I7-QwVBdAvMirMLEkAVoqCjiNfZrwpSEygK9oZDARI0W8yPskFDYwMMDVkfAB5VA1QMUANRCAZSAlQFB1VZBAIYSApRAR0NDQJTHVJRBlIYCnYEXhVQXQs",
          "name": "Công Ty TNHH Giao Nhận Vận Tải Đường Biển & Đường Không Việt Nam",
          "formatted": "Công Ty TNHH Giao Nhận Vận Tải Đường Biển & Đường Không Việt Nam, Phường Kim Liên, Thành phố Hà Nội",
          "components": {
            "detail": null,
            "street": null,
            "ward": "Phường Kim Liên",
            "province_city": "Thành phố Hà Nội",
            "district": null
          },
          "city": "Thành phố Hà Nội",
          "entry_points": [],
          "distance": 2.7451239904115763,
          "source": "vietmap_v4"
        }
      ],
      "status": "needs_clarification"
    },
    "destination": {
      "address_name": null,
      "requested_name": null,
      "input_level": "place",
      "coords_purpose": "service_area_reference",
      "service_area_allowed": false,
      "needs_pickup_detail": false,
      "customer_composed": false,
      "raw": null,
      "formatted": null,
      "coords": null,
      "components": {},
      "note": null,
      "place_id": null,
      "gate_id": null,
      "location_precision": "unknown",
      "is_mega_poi": false,
      "default_point_used": false,
      "gate_resolved": false,
      "requires_confirmation": false,
      "clarification_kind": null,
      "candidates": [],
      "status": "empty"
    },
    "pickup_time": {
      "value": "now",
      "raw": null,
      "anchored_at": null,
      "status": "extracted"
    },
    "vehicle_type": {
      "value": null,
      "status": "empty"
    },
    "stopovers": [],
    "passengers": {
      "value": null,
      "status": "empty"
    },
    "general_note": null,
    "distance_km": null,
    "duration_minutes": null
  },
  "action": {
    "action_type": "clarify_address",
    "target_slots": [
      "pickup"
    ],
    "metadata": {
      "type": "ab"
    }
  },
  "qa": null,
  "extracted": [
    {
      "slot_name": "pickup",
      "value": "số 999999 đường Không Tồn Tại XYZ, Hà Nội",
      "source_text": "số 999999 đường Không Tồn Tại XYZ, Hà Nội",
      "metadata": {
        "operation": "replace",
        "raw_full": "số 999999 đường Không Tồn Tại XYZ, Hà Nội"
      }
    }
  ]
}
```

## address_coordinates — lượt 1

Khách: Đón tôi tại 21.0285, 105.8542

Bot: Dạ em chưa tìm được địa điểm này. Mình cho em tên địa điểm, xã/phường và tỉnh/thành rõ hơn ạ?

Xử lý: 0.990s; chờ hạn mức: 7.606s; NLU error: None; trạng thái: collecting; bookings: 0

```json
{
  "slots": {
    "pickup": {
      "address_name": null,
      "requested_name": null,
      "input_level": "place",
      "coords_purpose": "service_area_reference",
      "service_area_allowed": false,
      "needs_pickup_detail": false,
      "customer_composed": false,
      "raw": "21.0285, 105.8542",
      "formatted": null,
      "coords": null,
      "components": {},
      "note": null,
      "place_id": null,
      "gate_id": null,
      "location_precision": "unknown",
      "is_mega_poi": false,
      "default_point_used": false,
      "gate_resolved": false,
      "requires_confirmation": false,
      "clarification_kind": "not_found",
      "candidates": [],
      "status": "needs_clarification"
    },
    "destination": {
      "address_name": null,
      "requested_name": null,
      "input_level": "place",
      "coords_purpose": "service_area_reference",
      "service_area_allowed": false,
      "needs_pickup_detail": false,
      "customer_composed": false,
      "raw": null,
      "formatted": null,
      "coords": null,
      "components": {},
      "note": null,
      "place_id": null,
      "gate_id": null,
      "location_precision": "unknown",
      "is_mega_poi": false,
      "default_point_used": false,
      "gate_resolved": false,
      "requires_confirmation": false,
      "clarification_kind": null,
      "candidates": [],
      "status": "empty"
    },
    "pickup_time": {
      "value": "now",
      "raw": null,
      "anchored_at": null,
      "status": "extracted"
    },
    "vehicle_type": {
      "value": null,
      "status": "empty"
    },
    "stopovers": [],
    "passengers": {
      "value": null,
      "status": "empty"
    },
    "general_note": null,
    "distance_km": null,
    "duration_minutes": null
  },
  "action": {
    "action_type": "clarify_address",
    "target_slots": [
      "pickup"
    ],
    "metadata": {
      "type": "not_found"
    }
  },
  "qa": null,
  "extracted": [
    {
      "slot_name": "pickup",
      "value": "21.0285, 105.8542",
      "source_text": "21.0285, 105.8542",
      "metadata": {
        "operation": "replace"
      }
    }
  ]
}
```

## address_plus_code — lượt 1

Khách: Đón tôi tại 2VHR+G9 Hà Nội

Bot: Dạ có phải mình muốn đón tại 2VHR+G9, Phường Long Biên, Thành phố Hà Nội không ạ?

Xử lý: 2.628s; chờ hạn mức: 8.959s; NLU error: None; trạng thái: collecting; bookings: 0

```json
{
  "slots": {
    "pickup": {
      "address_name": "2VHR+G9",
      "requested_name": "2VHR+G9",
      "input_level": "place",
      "coords_purpose": "service_area_reference",
      "service_area_allowed": true,
      "needs_pickup_detail": false,
      "customer_composed": false,
      "raw": "2VHR+G9 Hà Nội",
      "formatted": "2VHR+G9, Phường Long Biên, Thành phố Hà Nội",
      "coords": {
        "lat": 21.0288125,
        "lng": 105.8909375
      },
      "components": {
        "detail": null,
        "street": null,
        "ward": "Phường Long Biên",
        "province_city": "Thành phố Hà Nội",
        "district": null
      },
      "note": null,
      "place_id": "vm:ADDRESS:MM00551B03515A0D031F53095302181A0D0C5314515603591F67783719210C5D7604544507",
      "gate_id": null,
      "location_precision": "anchor",
      "is_mega_poi": false,
      "default_point_used": false,
      "gate_resolved": false,
      "requires_confirmation": true,
      "clarification_kind": null,
      "candidates": [],
      "status": "extracted"
    },
    "destination": {
      "address_name": null,
      "requested_name": null,
      "input_level": "place",
      "coords_purpose": "service_area_reference",
      "service_area_allowed": false,
      "needs_pickup_detail": false,
      "customer_composed": false,
      "raw": null,
      "formatted": null,
      "coords": null,
      "components": {},
      "note": null,
      "place_id": null,
      "gate_id": null,
      "location_precision": "unknown",
      "is_mega_poi": false,
      "default_point_used": false,
      "gate_resolved": false,
      "requires_confirmation": false,
      "clarification_kind": null,
      "candidates": [],
      "status": "empty"
    },
    "pickup_time": {
      "value": "now",
      "raw": null,
      "anchored_at": null,
      "status": "extracted"
    },
    "vehicle_type": {
      "value": null,
      "status": "empty"
    },
    "stopovers": [],
    "passengers": {
      "value": null,
      "status": "empty"
    },
    "general_note": null,
    "distance_km": null,
    "duration_minutes": null
  },
  "action": {
    "action_type": "confirm_slots",
    "target_slots": [
      "pickup"
    ],
    "metadata": {
      "type": "proposed_address"
    }
  },
  "qa": null,
  "extracted": [
    {
      "slot_name": "pickup",
      "value": "2VHR+G9 Hà Nội",
      "source_text": "2VHR+G9 Hà Nội",
      "metadata": {
        "operation": "replace",
        "raw_full": "2VHR+G9 Hà Nội"
      }
    }
  ]
}
```

## address_crm — lượt 1

Khách: Đón tôi tại nhà tôi

Bot: Dạ một là Hải Sản Nhà Tôi, Phường Giảng Võ; hai là Nhà Hàng Nhà Tôi, Phường Hồng Hà. Cả hai đều ở Thành phố Hà Nội. Mình chọn địa điểm một hay hai ạ?

Xử lý: 1.339s; chờ hạn mức: 7.320s; NLU error: None; trạng thái: collecting; bookings: 0

```json
{
  "slots": {
    "pickup": {
      "address_name": null,
      "requested_name": null,
      "input_level": "place",
      "coords_purpose": "service_area_reference",
      "service_area_allowed": false,
      "needs_pickup_detail": false,
      "customer_composed": false,
      "raw": "nhà tôi",
      "formatted": null,
      "coords": null,
      "components": {},
      "note": null,
      "place_id": null,
      "gate_id": null,
      "location_precision": "unknown",
      "is_mega_poi": false,
      "default_point_used": false,
      "gate_resolved": false,
      "requires_confirmation": false,
      "clarification_kind": "ab",
      "candidates": [
        {
          "ref_id": "auto:RAlSCTMtfAgeU34tcWZ7d3Q7HlA3AyFvCniEiMVcRmOEgpUMEipd8MNCYfGZDwlZABwaBQZSHVFXAFYcCQhXA10EVgVLAARTAFQFAFJTBAoZXXQDXl5RDg4",
          "name": "Hải Sản Nhà Tôi",
          "formatted": "Hải Sản Nhà Tôi, Phường Giảng Võ, Thành phố Hà Nội",
          "components": {
            "detail": null,
            "street": null,
            "ward": "Phường Giảng Võ",
            "province_city": "Thành phố Hà Nội",
            "district": null
          },
          "city": "Thành phố Hà Nội",
          "entry_points": [],
          "distance": 1.9412130981789146,
          "source": "vietmap_v4"
        },
        {
          "ref_id": "auto:RAlSCTMtfAhkEhxTWx1aQ1kPXxVTXwVDCn4N8cYVLvPFVlFCfAz2k0M29oZEXQlQAwMEAAFXGldaB1IYHwhWBVIAUQsjWVoRV18O",
          "name": "Nhà Hàng Nhà Tôi",
          "formatted": "Nhà Hàng Nhà Tôi, Phường Hồng Hà, Thành phố Hà Nội",
          "components": {
            "detail": null,
            "street": null,
            "ward": "Phường Hồng Hà",
            "province_city": "Thành phố Hà Nội",
            "district": null
          },
          "city": "Thành phố Hà Nội",
          "entry_points": [],
          "distance": 1.9213847260829715,
          "source": "vietmap_v4"
        }
      ],
      "status": "needs_clarification"
    },
    "destination": {
      "address_name": null,
      "requested_name": null,
      "input_level": "place",
      "coords_purpose": "service_area_reference",
      "service_area_allowed": false,
      "needs_pickup_detail": false,
      "customer_composed": false,
      "raw": null,
      "formatted": null,
      "coords": null,
      "components": {},
      "note": null,
      "place_id": null,
      "gate_id": null,
      "location_precision": "unknown",
      "is_mega_poi": false,
      "default_point_used": false,
      "gate_resolved": false,
      "requires_confirmation": false,
      "clarification_kind": null,
      "candidates": [],
      "status": "empty"
    },
    "pickup_time": {
      "value": "now",
      "raw": null,
      "anchored_at": null,
      "status": "extracted"
    },
    "vehicle_type": {
      "value": null,
      "status": "empty"
    },
    "stopovers": [],
    "passengers": {
      "value": null,
      "status": "empty"
    },
    "general_note": null,
    "distance_km": null,
    "duration_minutes": null
  },
  "action": {
    "action_type": "clarify_address",
    "target_slots": [
      "pickup"
    ],
    "metadata": {
      "type": "ab"
    }
  },
  "qa": null,
  "extracted": [
    {
      "slot_name": "pickup",
      "value": "nhà tôi",
      "source_text": "nhà tôi",
      "metadata": {
        "operation": "replace",
        "raw_full": "nhà tôi"
      }
    }
  ]
}
```

## address_conflict — lượt 1

Khách: Đón tôi tại sân bay Nội Bài, Thành phố Hồ Chí Minh

Bot: Dạ em chưa xử lý được câu vừa rồi. Mình thử nói lại giúp em ạ?

Xử lý: 0.358s; chờ hạn mức: 8.581s; NLU error: {'provider': 'groq', 'code': 'provider_error'}; trạng thái: collecting; bookings: 0

```json
{
  "slots": {
    "pickup": {
      "address_name": null,
      "requested_name": null,
      "input_level": "place",
      "coords_purpose": "service_area_reference",
      "service_area_allowed": false,
      "needs_pickup_detail": false,
      "customer_composed": false,
      "raw": null,
      "formatted": null,
      "coords": null,
      "components": {},
      "note": null,
      "place_id": null,
      "gate_id": null,
      "location_precision": "unknown",
      "is_mega_poi": false,
      "default_point_used": false,
      "gate_resolved": false,
      "requires_confirmation": false,
      "clarification_kind": null,
      "candidates": [],
      "status": "empty"
    },
    "destination": {
      "address_name": null,
      "requested_name": null,
      "input_level": "place",
      "coords_purpose": "service_area_reference",
      "service_area_allowed": false,
      "needs_pickup_detail": false,
      "customer_composed": false,
      "raw": null,
      "formatted": null,
      "coords": null,
      "components": {},
      "note": null,
      "place_id": null,
      "gate_id": null,
      "location_precision": "unknown",
      "is_mega_poi": false,
      "default_point_used": false,
      "gate_resolved": false,
      "requires_confirmation": false,
      "clarification_kind": null,
      "candidates": [],
      "status": "empty"
    },
    "pickup_time": {
      "value": null,
      "raw": null,
      "anchored_at": null,
      "status": "empty"
    },
    "vehicle_type": {
      "value": null,
      "status": "empty"
    },
    "stopovers": [],
    "passengers": {
      "value": null,
      "status": "empty"
    },
    "general_note": null,
    "distance_km": null,
    "duration_minutes": null
  },
  "action": {
    "action_type": "general_reply",
    "target_slots": [],
    "metadata": {
      "type": "nlu_retry"
    }
  },
  "qa": null,
  "extracted": []
}
```

## address_remote — lượt 1

Khách: Đón tôi tại bản Cát Cát, Sa Pa, Lào Cai

Bot: Dạ em chưa tìm được địa điểm này. Mình cho em tên địa điểm, xã/phường và tỉnh/thành rõ hơn ạ?

Xử lý: 2.065s; chờ hạn mức: 0.000s; NLU error: None; trạng thái: collecting; bookings: 0

```json
{
  "slots": {
    "pickup": {
      "address_name": null,
      "requested_name": null,
      "input_level": "place",
      "coords_purpose": "service_area_reference",
      "service_area_allowed": false,
      "needs_pickup_detail": false,
      "customer_composed": false,
      "raw": "bản Cát Cát, Sa Pa, Lào Cai",
      "formatted": null,
      "coords": null,
      "components": {},
      "note": null,
      "place_id": null,
      "gate_id": null,
      "location_precision": "unknown",
      "is_mega_poi": false,
      "default_point_used": false,
      "gate_resolved": false,
      "requires_confirmation": false,
      "clarification_kind": "not_found",
      "candidates": [],
      "status": "needs_clarification"
    },
    "destination": {
      "address_name": null,
      "requested_name": null,
      "input_level": "place",
      "coords_purpose": "service_area_reference",
      "service_area_allowed": false,
      "needs_pickup_detail": false,
      "customer_composed": false,
      "raw": null,
      "formatted": null,
      "coords": null,
      "components": {},
      "note": null,
      "place_id": null,
      "gate_id": null,
      "location_precision": "unknown",
      "is_mega_poi": false,
      "default_point_used": false,
      "gate_resolved": false,
      "requires_confirmation": false,
      "clarification_kind": null,
      "candidates": [],
      "status": "empty"
    },
    "pickup_time": {
      "value": "now",
      "raw": null,
      "anchored_at": null,
      "status": "extracted"
    },
    "vehicle_type": {
      "value": null,
      "status": "empty"
    },
    "stopovers": [],
    "passengers": {
      "value": null,
      "status": "empty"
    },
    "general_note": null,
    "distance_km": null,
    "duration_minutes": null
  },
  "action": {
    "action_type": "clarify_address",
    "target_slots": [
      "pickup"
    ],
    "metadata": {
      "type": "not_found"
    }
  },
  "qa": null,
  "extracted": [
    {
      "slot_name": "pickup",
      "value": "bản Cát Cát, Sa Pa, Lào Cai",
      "source_text": "bản Cát Cát, Sa Pa, Lào Cai",
      "metadata": {
        "operation": "replace",
        "raw_full": "bản Cát Cát, Sa Pa, Lào Cai"
      }
    }
  ]
}
```

## address_diacritics_variant — lượt 1

Khách: Đón tôi tại Hồ Hoàn Kiếm, Hà Nội

Bot: Dạ một là Phố Hồ Hoàn Kiếm; hai là 34 Hồ Hoàn Kiếm. Cả hai đều ở Phường Hoàn Kiếm, Thành phố Hà Nội. Mình chọn địa điểm một hay hai ạ?

Xử lý: 2.189s; chờ hạn mức: 7.888s; NLU error: None; trạng thái: collecting; bookings: 0

```json
{
  "slots": {
    "pickup": {
      "address_name": null,
      "requested_name": null,
      "input_level": "place",
      "coords_purpose": "service_area_reference",
      "service_area_allowed": false,
      "needs_pickup_detail": false,
      "customer_composed": false,
      "raw": "Hồ Hoàn Kiếm, Hà Nội",
      "formatted": null,
      "coords": null,
      "components": {},
      "note": null,
      "place_id": null,
      "gate_id": null,
      "location_precision": "unknown",
      "is_mega_poi": false,
      "default_point_used": false,
      "gate_resolved": false,
      "requires_confirmation": false,
      "clarification_kind": "ab",
      "candidates": [
        {
          "ref_id": "auto:RAkPYDcwcHd5XARbVBoAAQEFHwdXAwNPV1FTVwdWAgddWVBXC10NUloAAQIdA1QAVx4HAgEGGFVVUgEaBQBcUFFXVABVAQJUAlEOYwuDjqMNLtPZoQ18WvbDQ0IqX4OXjl1eCVQESABWCQ9XClEFA1NSBQIdVAlTAhgaDQBQHFRTA1lrUFwWV10O",
          "name": "Phố Hồ Hoàn Kiếm",
          "formatted": "Phố Hồ Hoàn Kiếm, Phường Hoàn Kiếm, Thành phố Hà Nội",
          "components": {
            "detail": null,
            "street": null,
            "ward": "Phường Hoàn Kiếm",
            "province_city": "Thành phố Hà Nội",
            "district": null
          },
          "city": "Thành phố Hà Nội",
          "entry_points": [],
          "distance": 1.8398278498743754,
          "source": "vietmap_v4"
        },
        {
          "ref_id": "auto:RAldCSImcWBoNWFYAm93d3NabyFUB1UeBQVXdF0GUhAt2Y3xEixa8MMMFXlEh4jdXxYPBwRNHVFTBFQYAgdUAlYFVgVeCQZXHFwAAFJWAgIeVAJSAh0ADnMCQREEDVEZCniEifUVLl-mmFhCeQ3UidwP",
          "name": "34 Hồ Hoàn Kiếm",
          "formatted": "34 Hồ Hoàn Kiếm, Phường Hoàn Kiếm, Thành phố Hà Nội",
          "components": {
            "detail": null,
            "street": null,
            "ward": "Phường Hoàn Kiếm",
            "province_city": "Thành phố Hà Nội",
            "district": null
          },
          "city": "Thành phố Hà Nội",
          "entry_points": [],
          "distance": 1.8275911688052378,
          "source": "vietmap_v4"
        }
      ],
      "status": "needs_clarification"
    },
    "destination": {
      "address_name": null,
      "requested_name": null,
      "input_level": "place",
      "coords_purpose": "service_area_reference",
      "service_area_allowed": false,
      "needs_pickup_detail": false,
      "customer_composed": false,
      "raw": null,
      "formatted": null,
      "coords": null,
      "components": {},
      "note": null,
      "place_id": null,
      "gate_id": null,
      "location_precision": "unknown",
      "is_mega_poi": false,
      "default_point_used": false,
      "gate_resolved": false,
      "requires_confirmation": false,
      "clarification_kind": null,
      "candidates": [],
      "status": "empty"
    },
    "pickup_time": {
      "value": "now",
      "raw": null,
      "anchored_at": null,
      "status": "extracted"
    },
    "vehicle_type": {
      "value": null,
      "status": "empty"
    },
    "stopovers": [],
    "passengers": {
      "value": null,
      "status": "empty"
    },
    "general_note": null,
    "distance_km": null,
    "duration_minutes": null
  },
  "action": {
    "action_type": "clarify_address",
    "target_slots": [
      "pickup"
    ],
    "metadata": {
      "type": "ab"
    }
  },
  "qa": null,
  "extracted": [
    {
      "slot_name": "pickup",
      "value": "Hồ Hoàn Kiếm, Hà Nội",
      "source_text": "Hồ Hoàn Kiếm, Hà Nội",
      "metadata": {
        "operation": "replace",
        "raw_full": "Hồ Hoàn Kiếm, Hà Nội"
      }
    }
  ]
}
```

## address_number_name — lượt 1

Khách: Đón tôi tại bệnh viện 108, Hà Nội

Bot: Dạ một là Tập Thể Bệnh Viện 108; hai là Căng Tin Bệnh Viện 108. Cả hai đều ở Phường Hai Bà Trưng, Thành phố Hà Nội. Mình chọn địa điểm một hay hai ạ?

Xử lý: 1.798s; chờ hạn mức: 7.749s; NLU error: None; trạng thái: collecting; bookings: 0

```json
{
  "slots": {
    "pickup": {
      "address_name": null,
      "requested_name": null,
      "input_level": "place",
      "coords_purpose": "service_area_reference",
      "service_area_allowed": false,
      "needs_pickup_detail": false,
      "customer_composed": false,
      "raw": "bệnh viện 108, Hà Nội",
      "formatted": null,
      "coords": null,
      "components": {},
      "note": null,
      "place_id": null,
      "gate_id": null,
      "location_precision": "unknown",
      "is_mega_poi": false,
      "default_point_used": false,
      "gate_resolved": false,
      "requires_confirmation": false,
      "clarification_kind": "ab",
      "candidates": [
        {
          "ref_id": "auto:RAlSCTMtfAhOVgUGVx0AURhQFFYFG1YUA1JIC1MNAB1SCFJQBgUNV1EDBFEWMtPYn10UYV2CluFBdIOWtl4NEjBch4viVhZTAlwOCFFTGwIcXgdbARYFBQBNFVdYB1UVBwsjUwpGAwte",
          "name": "Tập Thể Bệnh Viện 108",
          "formatted": "Tập Thể Bệnh Viện 108, Phường Hai Bà Trưng, Thành phố Hà Nội",
          "components": {
            "detail": null,
            "street": null,
            "ward": "Phường Hai Bà Trưng",
            "province_city": "Thành phố Hà Nội",
            "district": null
          },
          "city": "Thành phố Hà Nội",
          "entry_points": [],
          "distance": 3.1826552727939927,
          "source": "vietmap_v4"
        },
        {
          "ref_id": "auto:RAlSCTMtfAgfI3w1cxRlfn4pZyMrby1rCnOhsQhSRmQMVhYg09-yXQtCY1vM3bUMEhwEDQ5YH1NPBlMaCQVcC1IAVQdXDA1TAlEbC1VSBwoYUgRSCxkNDnMCQREEDVk",
          "name": "Căng Tin Bệnh Viện 108",
          "formatted": "Căng Tin Bệnh Viện 108, Phường Hai Bà Trưng, Thành phố Hà Nội",
          "components": {
            "detail": null,
            "street": null,
            "ward": "Phường Hai Bà Trưng",
            "province_city": "Thành phố Hà Nội",
            "district": null
          },
          "city": "Thành phố Hà Nội",
          "entry_points": [],
          "distance": 3.3293855953776235,
          "source": "vietmap_v4"
        }
      ],
      "status": "needs_clarification"
    },
    "destination": {
      "address_name": null,
      "requested_name": null,
      "input_level": "place",
      "coords_purpose": "service_area_reference",
      "service_area_allowed": false,
      "needs_pickup_detail": false,
      "customer_composed": false,
      "raw": null,
      "formatted": null,
      "coords": null,
      "components": {},
      "note": null,
      "place_id": null,
      "gate_id": null,
      "location_precision": "unknown",
      "is_mega_poi": false,
      "default_point_used": false,
      "gate_resolved": false,
      "requires_confirmation": false,
      "clarification_kind": null,
      "candidates": [],
      "status": "empty"
    },
    "pickup_time": {
      "value": "now",
      "raw": null,
      "anchored_at": null,
      "status": "extracted"
    },
    "vehicle_type": {
      "value": null,
      "status": "empty"
    },
    "stopovers": [],
    "passengers": {
      "value": null,
      "status": "empty"
    },
    "general_note": null,
    "distance_km": null,
    "duration_minutes": null
  },
  "action": {
    "action_type": "clarify_address",
    "target_slots": [
      "pickup"
    ],
    "metadata": {
      "type": "ab"
    }
  },
  "qa": null,
  "extracted": [
    {
      "slot_name": "pickup",
      "value": "bệnh viện 108, Hà Nội",
      "source_text": "bệnh viện 108, Hà Nội",
      "metadata": {
        "operation": "replace",
        "raw_full": "bệnh viện 108, Hà Nội"
      }
    }
  ]
}
```

## catalog_choice — lượt 1

Khách: Đi Vincom

Bot: Dạ em chưa xử lý được câu vừa rồi. Mình thử nói lại giúp em ạ?

Xử lý: 0.389s; chờ hạn mức: 8.152s; NLU error: {'provider': 'groq', 'code': 'provider_error'}; trạng thái: collecting; bookings: 0

```json
{
  "slots": {
    "pickup": {
      "address_name": null,
      "requested_name": null,
      "input_level": "place",
      "coords_purpose": "service_area_reference",
      "service_area_allowed": false,
      "needs_pickup_detail": false,
      "customer_composed": false,
      "raw": null,
      "formatted": null,
      "coords": null,
      "components": {},
      "note": null,
      "place_id": null,
      "gate_id": null,
      "location_precision": "unknown",
      "is_mega_poi": false,
      "default_point_used": false,
      "gate_resolved": false,
      "requires_confirmation": false,
      "clarification_kind": null,
      "candidates": [],
      "status": "empty"
    },
    "destination": {
      "address_name": null,
      "requested_name": null,
      "input_level": "place",
      "coords_purpose": "service_area_reference",
      "service_area_allowed": false,
      "needs_pickup_detail": false,
      "customer_composed": false,
      "raw": null,
      "formatted": null,
      "coords": null,
      "components": {},
      "note": null,
      "place_id": null,
      "gate_id": null,
      "location_precision": "unknown",
      "is_mega_poi": false,
      "default_point_used": false,
      "gate_resolved": false,
      "requires_confirmation": false,
      "clarification_kind": null,
      "candidates": [],
      "status": "empty"
    },
    "pickup_time": {
      "value": null,
      "raw": null,
      "anchored_at": null,
      "status": "empty"
    },
    "vehicle_type": {
      "value": null,
      "status": "empty"
    },
    "stopovers": [],
    "passengers": {
      "value": null,
      "status": "empty"
    },
    "general_note": null,
    "distance_km": null,
    "duration_minutes": null
  },
  "action": {
    "action_type": "general_reply",
    "target_slots": [],
    "metadata": {
      "type": "nlu_retry"
    }
  },
  "qa": null,
  "extracted": []
}
```
