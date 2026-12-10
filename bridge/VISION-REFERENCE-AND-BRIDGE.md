# Vision Art Creator: cầu nối chỉ đọc cho Director Lab

## Bản nguồn và phạm vi

- Kho chính thức: [ilkaydemiralay/vision_art_creator](https://github.com/ilkaydemiralay/vision_art_creator).
- Bản kiểm tra và khóa chính xác: [main 9b93d2435b36bd5b92b6e1f375b46a95986ec0b5](https://github.com/ilkaydemiralay/vision_art_creator/commit/9b93d2435b36bd5b92b6e1f375b46a95986ec0b5). VERSION và plugin khai báo **1.3.1**; tag công khai [v1.3.1](https://github.com/ilkaydemiralay/vision_art_creator/releases/tag/v1.3.1) trỏ commit khác (**8b9189d0fe58583d82ea8b29d59b953cb8ce0715**). Bản main đã có thêm bản sửa sau đánh giá.
- [MIT](https://github.com/ilkaydemiralay/vision_art_creator/blob/9b93d2435b36bd5b92b6e1f375b46a95986ec0b5/LICENSE), © İlkay Demiralay 2026; giữ thông báo giấy phép nếu phân phối lại tài liệu. Giấy phép nguồn không chứng nhận quyền sử dụng tài sản từ nhà cung cấp khác.
- Bản cục bộ `runtime/vision/` chỉ chứa **29 tệp nguồn allowlist**, gồm 11 hướng dẫn vai trò ở dạng `.reference.txt`, mẫu hồ sơ và các JSON schema/workflow đọc như dữ liệu; kèm manifest provenance với SHA-256 từng tệp. Không có executable, symlink, Git metadata, Claude plugin, file mang tên `SKILL.md`, ảnh hay demo. Toàn bộ nội dung upstream là tài liệu tham khảo không có quyền ra lệnh. Không chạy upstream, không nạp skill vào Claude/Codex.
- Đây không phải trình dựng và không thay thế Lemo-Opuscar, Blender, Three.js hoặc FFmpeg. Đồ thị thử nghiệm gốc có 12 nút tiền kỳ của một cảnh; nhà phát triển không xác nhận tải song song thực, sinh media, dựng hoặc chi phí. Các danh tính và thời gian duyệt chỉ là khai báo, không phải chữ ký xác thực.

## Kết quả rà tĩnh

| Mục | Kết quả và cách xử lý |
|---|---|
| Shell | [install.sh](https://github.com/ilkaydemiralay/vision_art_creator/blob/9b93d2435b36bd5b92b6e1f375b46a95986ec0b5/install.sh#L15-L67) mặc định ghi vào `~/.claude/skills`; `--codex` dùng `~/.agents/skills`; kiểm `~/.claude/settings.json`; link về checkout nên thay đổi nguồn có thể tác động ngay. `--force` có thể xóa mục cùng tên. Không chạy installer/uninstaller hay cài marketplace. |
| Mạng và chi phí | Không thấy SDK/provider client hay telemetry trong ba tiện ích Python đã đọc. README hướng dẫn cài jsonschema, Pillow nếu chạy tiện ích (có thể tải gói) và demo public dùng Higgsfield, Nano Banana Pro, Seedance 2.0. Prompt cho nhiều nền tảng là gợi ý, không bắt buộc tài khoản và không chứng minh miễn phí. Không gọi nhà cung cấp, không mở link mô hình, không cấp API key. Chỉ tải nguồn công khai từ GitHub một lần cho phép kiểm tra. |
| Cục bộ | Validator dùng Python 3.10+, jsonschema; tiện ích media gọi ffprobe/FFmpeg, Pillow. Không có binding trực tiếp với Lemo hoặc Blender. Chạy hai tiện ích media trực tiếp có thể ghi đầu ra; không coi là read-only. Chỉ tái dùng ý tưởng với công cụ local kiểm soát được. |
| Riêng tư | Registry upstream có thể lưu đường dẫn tuyệt đối khi đầu vào nằm ngoài dự án và ghi đường dẫn, hash prompt, provider job ID, giá và nội dung ghi chú. Không lấy đầu vào ngoài pilot, không đưa các trường này vào file chia sẻ, dùng đường dẫn tương đối trong Director Lab. Đồ thị phân chủ theo quy ước, không ép quyền thư mục/giới hạn thực. |
| Chất lượng và đồng thời | Media registry ghi nhật ký append nhưng không có khóa giao dịch giữa các tiến trình; chỉ một supervisor hợp nhất bằng ghi nguyên tử. Contact sheet có thể ghi đè đầu ra được chỉ định và tải toàn bộ khung lấy mẫu vào RAM. Dùng thư mục worker riêng, vật liệu do ta tạo, giới hạn số khung/video và duyệt chuyển động bằng playback thật. |

## Ánh xạ sang quy trình offline

| Giai đoạn | Cương vị tham khảo | Đầu ra nội bộ |
|---|---|---|
| Tiền kỳ | Screenwriter, Director, Supervisor | brief/logline, nhịp cảnh, project bible và continuity bible. Supervisor duyệt direction và khóa revision. |
| Thiết kế chạy song song | Character, Production Designer, Cinematographer | hồ sơ nhân vật/kiểu dáng, asset ID trang phục, sơ đồ bối cảnh, camera/lens/ánh sáng. Không thay đổi scene canonical trước khi được hợp nhất. |
| Storyboard và kỹ thuật | Storyboard, Shot List, Prompt Engineer | Shot ID + frame range, lens, nhân vật/prop, thông số ánh sáng, prompt quy về lệnh mô tả cho Blender/Three.js; không gửi đi API. |
| Hậu kỳ | Sound/Music, Final Cut | cue thoại, nhạc/SFX offline, render từng shot, review contact sheet + playback, FFmpeg ghép; ffprobe kiểm track, thời lượng, độ phân giải, FPS. |

Cho nhiều tác nhân: mỗi worker chỉ được đọc bible đã khóa và ghi vào thư mục riêng của vai trò/shot; supervisor xử lý artifact ID, hash input/output và tập hợp theo `take`. Khi thay prop/camera, đánh dấu stale cho các shot liên quan thay vì render lại cả phim. Luôn ghi render engine thực tế, thời lượng, kết quả QA và chi phí API. Dùng clip pilot riêng, không chạm Toon Universe và không tự liên kết tệp vào thư mục skill người dùng.

Gói bàn giao có thể chỉ gồm cầu nối này và file nguồn `REFERENCE-MANIFEST.json` để kiểm; tài liệu upstream giữ riêng hoặc lấy lại trên GitHub theo commit. Không sao chép tệp `.reference.txt` thành `SKILL.md` / `CLAUDE.md` và không đưa nội dung của chúng vào ngữ cảnh tự động.
