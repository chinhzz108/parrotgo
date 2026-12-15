# Lỗi hội thoại phát hiện

Các ca FAIL vẫn là FAIL; không tự sửa bot hoặc oracle.

## context:not_reached:cancel_pending

10 ca. Ví dụ: flow_10_cancel_pending, asr_10_cancel_pending, address_02_cancel_pending, address_12_cancel_pending, correction_04_cancel_pending, confirmation_02_cancel_pending, qa_02_cancel_pending, recovery_04_cancel_pending

## expected:state.booking_slots.pickup:unchanged

1 ca. Ví dụ: confirmation_10_scheduled

## expected:state.booking_slots.pickup_time:unchanged

1 ca. Ví dụ: qa_08_vehicle_known

## expected:state.booking_slots.vehicle_type.value:eq

2 ca. Ví dụ: correction_09_destination_confirmed, correction_10_vehicle_known
