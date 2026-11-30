# Kiểm thử

- `test_pipeline.py`: điều phối, preflight, mode, cancellation, SRT, config, validate response,
  chỉnh sửa không gọi lại AI và giữ file khi dữ liệu sai. Provider AI/download được kiểm soát.
- `test_workflow_ui.py`: tự hiện tùy chọn sau paste, sidebar, UI language, editor, stale probe,
  Stop và không báo hoàn thành sai. Qt chạy offscreen.
- `test_media_integration.py`: video tổng hợp thật → HTTP localhost → yt-dlp download →
  FFmpeg MP4/mov_text → PyAV kiểm tra track → xuất lại sau sửa; giữ file nguồn/bản đã lưu khi lỗi.
- `test_ollama_integration.py`: HTTP adapter thật gọi server localhost kiểm soát, kiểm tra batch,
  retry, schema và ánh xạ ID. Không phải Ollama/LLM thật.
- `test_burned_subtitles.py`: FFmpeg/PyAV thật, xác minh pixel chữ Việt và nền bán trong suốt theo cue,
  dải nền dưới hình, tái xuất/rollback, Unicode path và tương thích manifest track mềm cũ.
- `test_narration.py`: spectrum/PCM thật cho mute/volume/mix, timing/cache/rollback,
  consent/hủy request, preflight giọng Windows và hộp thoại VI/EN. Không gọi online trong test.

Chạy từ gốc bằng `.venv/Scripts/python.exe -X utf8 -m pytest code/tests`.
Marker `integration` cần thư viện processing và local socket/FFmpeg; không gọi dịch vụ bên ngoài.
Không có test tự tải Whisper/Qwen hoặc dùng video cá nhân. Chất lượng AI cần thử nghiệm riêng.
