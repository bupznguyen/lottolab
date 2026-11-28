# LottoLab Forward Validation Protocol & Epistemic Registry
## Post-v0.5.2 Operational Baseline Specification

**Effective Date:** October 2026  
**Applicable Baseline:** LottoLab v0.5.2 (CURRENT_KNOWN_GOOD_RELEASE)  
**System State:** FROZEN DEVELOPMENT / MAINTENANCE & FORWARD VALIDATION MODE  

---

## 1. Nguyên Tắc Phương Pháp Luận Cốt Lõi (Methodological Core)

1. **Khóa Đơn Vị Quan Sát Độc Lập (Unit of Observation):**
   Mỗi loại hình xổ số (Power 6/55, Mega 6/45, Lotto 5/35) có không gian mẫu tổ hợp, xác suất trúng thưởng và cơ cấu giải thưởng hoàn toàn khác biệt.
   **Tuyệt đối không cộng dồn (pool) số kỳ quan sát giữa các trò chơi khác nhau để tính mốc đánh giá.**
   
   Đơn vị đo lường và đánh giá độc lập bắt buộc là:
   ```text
   GAME × MODEL_ID / MODEL_VERSION × FROZEN EVALUATION PROTOCOL × FORWARD DRAW
   ```

2. **Quy Tắc Pooling Xuyên Game (Cross-Game Pooling Policy):**
   - Không được tự ý gộp dữ liệu giữa các game nếu chưa **pre-register trước một metric chuẩn hóa hợp lệ** (ví dụ: p-value thống nhất theo kiểm định Monte Carlo hoặc điểm chuẩn hóa độ lệch chuẩn đối với phân phối hypergeometric lý thuyết).
   - Nghiêm cấm mọi hình thức thiết kế metric sau khi đã quan sát kết quả (HARKing / post-hoc metric design).

3. **Tính Nhân Quả và Khóa Thời Gian (Temporal Causality Invariant):**
   - **Dự đoán bắt buộc phải được tạo và khóa (cryptographically / tamper-evidently locked) TRƯỚC thời điểm mở thưởng chính thức.**
   - Sau khi đã khóa, nội dung dự đoán là bất biến (`IMMUTABLE`).
   - Kết quả quay thưởng chính thức được nhập sau khi kỳ quay hoàn tất và đối soát tự động với dự đoán đã khóa.

4. **Đóng Băng Tinh Chỉnh (No Live Tuning):**
   - Tuyệt đối không tinh chỉnh tham số, không điều chỉnh trọng số mô hình dựa trên các kết quả quay thưởng đang tích lũy trong giai đoạn Forward Validation.

---

## 2. Quy Chuẩn Vận Hành (Formal Policy Specification)

```yaml
FORWARD_VALIDATION_POLICY:
  prediction_created_before_draw: REQUIRED
  prediction_mutation_after_lock: FORBIDDEN
  result_source: OFFICIAL_OR_VERIFIED
  evaluation_after_result_available: REQUIRED
  model_tuning_from_live_forward_results: FORBIDDEN_DURING_FREEZE

FORMAL_REVIEW_THRESHOLD:
  unit: evaluated_draws
  threshold: 50
  scope: PER_GAME_PER_FROZEN_MODEL_VERSION

CROSS_GAME_POOLING:
  allowed: ONLY_IF_PRE_REGISTERED_NORMALIZED_METRIC_EXISTS

CHECKPOINT_MILESTONES:
  interim_sanity_review: 25_EVALUATED_DRAWS_PER_GAME_PER_MODEL
  formal_forward_evaluation: 50_EVALUATED_DRAWS_PER_GAME_PER_MODEL
```

---

## 3. Các Mốc Đánh Giá (Evaluation Checkpoints)

* **Mốc 25 Kỳ Quay Đã Đánh Giá (25 Evaluated Draws):**
  * Áp dụng độc lập cho từng cặp `(GAME, MODEL_VERSION)`.
  * Mục tiêu: Báo cáo kiểm tra độ tin cậy sơ bộ (Sanity Check), kiểm tra tính toàn vẹn của chuỗi băm sổ cái dự đoán và xác nhận không có dữ liệu bị rò rỉ (leakage).
* **Mốc 50 Kỳ Quay Đã Đánh Giá (50 Evaluated Draws):**
  * Áp dụng độc lập cho từng cặp `(GAME, MODEL_VERSION)`.
  * Mục tiêu: Mở đợt đánh giá thống kê chính thức đầu tiên (Formal Forward Evaluation Review) với kiểm định ý nghĩa thống kê và so sánh với baseline ngẫu nhiên lý thuyết.
