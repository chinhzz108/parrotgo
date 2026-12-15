# INT-02 integration and voice cost guard

## Yêu cầu và mục tiêu

Tích hợp LOC-01 với thay đổi voice mới nhất của main và bổ sung kiểm soát chi
phí theo phiên trước staging. Không gọi provider live và không thay đổi
production.

## Hành vi trước và sau

INT-02 is an uncommitted local integration worktree based on LOC-01
`07d5d90d70f9b8ef07aa6d0009fa363f783e4f42`. Main was verified at
`007ce6b864635f6c06819b9ba954d8ae2e216939`; its single follow-up commit was
applied as a patch, not merged, because external merge/push operations are not
authorized.

## File/module đã thay đổi

- `src/config.py`, `.env.example`: các cờ và giới hạn phiên.
- `src/services/voice_cost_guard.py`: bộ đếm phiên, deadline và khóa chia sẻ.
- `src/services/nlu/providers.py`, `src/services/map_budget.py`: reserve trước
  provider call, kể cả map executor thread.
- `src/services/voice_controller.py`, `src/livekit_agent.py`: reserve TTS,
  cleanup an toàn và tắt TTS prewarm mặc định.
- Các file voice/address/docs/tests: tích hợp main với LOC-01 và hồi quy.

## Quyết định kỹ thuật và lý do

- Kept LOC-01 bilingual language selection and added main's conservative Azure
  phrase list to the same STT instance.
- Kept main's one-top-address confirmation, alias normalization, ordered event
  publishing, and greeting echo protection.
- Preserved CONV-01, AUTH-01, BE-02 and booking reducer ownership from LOC-01.
- No production worktree or staging-preparation directory was modified.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Each voice controller owns a session budget with a monotonic duration deadline
and independent LLM, TTS, and map request ceilings. Reservation happens before
entering the relevant provider SDK. The map budget captures the session budget
before executor work begins, so map requests in worker threads share the same
locked ceiling. TTS prewarm is disabled by default and is also guarded by an
explicit flag.

The guard is process-local. It is not a provider billing or account-level hard
spend cap: provider-side retries, other processes, startup calls outside a
session, and provider pricing remain outside this implementation.

## Kiểm thử

- Cost-guard tests: 5 passed.
- Python compilation of changed modules: passed.
- `git diff --check`: passed.
- Full Python 3.11/3.12, Node, robustness, secret scan and change-report
  validation: not yet run in this worktree.
- No live provider calls were made.

## Hạn chế còn lại và cách hoàn tác

Session expiry rejects subsequent reservations but does not by itself terminate
the LiveKit room; the caller must handle the resulting safe failure path. The
guard does not cover provider requests made by unrelated HTTP routes or worker
processes. A follow-up review must run the complete test matrix and inspect all
startup/prewarm paths before any local commit or staging approval.
