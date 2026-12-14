# AI Film Production Studio
Repo riêng tư, tài liệu + kiểm thử, không có GitHub Actions. Không chép repo này vào dự án đang chạy.

- MASTER_MATRIX.xlsx: 19 repo được yêu cầu; Vision/Lemo/runtime ở tab bổ sung, tách audit và smoke.
- CHECKPOINT.md và CONTEXT.md: đường ngắn để phiên sau tiếp tục.
- AGENTS.md và CLAUDE.md: điều hướng, giới hạn và kiểm soát ngân sách.
- SKILLS_REGISTRY.md: bằng chứng nguồn ghim phiên bản, license và trạng thái.
- OPTIMIZATION.md: phép đo lặp lại được và phần chưa đo.
- runs/CP02-runtime-cpu/: kiểm thử runtime thật trên 2 vCPU (RUNTIME_REPORT.md, PRODUCTION_WORKFLOW.md, script cài đặt ghim phiên bản, script test, bằng chứng QA và hash video mẫu).

## Serial Studio · CP04

[Serial Studio](serial_studio/README.md) biên dịch truyện theo chương thành storyboard nhiều tập và render MP4 cục bộ. Dùng pilot **A Lamp for Low Water** để kiểm timeline, continuity, bộ nhớ, cache và đầu ra trước khi chạy phim dài. [QA](serial_studio/QA.md) ghi kết quả theo từng backend.
