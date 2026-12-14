# Bài làm Ngày 27 · FinOps

Họ tên: Đỗ Đức Duẩn
Mã sinh viên: 2A202603590

> Trả lời ngắn gọn, dẫn số liệu bạn chạy được. Câu hỏi đầy đủ nằm trong README của từng bài.

**Kết quả test:** `pytest -q` → **55 passed** (7/7 bài).

**Deliverables (chạy từ thư mục `exercises/`):**

| Deliverable | File |
|---|---|
| Cost ledger per resolved ticket (bài 1) | `results/ex01_cost_ledger.txt` |
| Showback report Markdown (bài 2) | `showback.md` |
| Router Pareto (bài 3) | `pareto.csv`, biểu đồ `pareto.svg` (sinh bằng `ex03_cascade_pareto/plot_pareto.py`), bảng quét `results/ex03_sweep.txt` |
| Script pass/fail cho mỗi lần cắt (bài 7) | `results/ex07_gate.txt` (4 ứng viên, kèm exit code) |
| Output các bài còn lại | `results/ex04_caching.txt`, `results/ex05_trap.txt`, `results/ex06_sampling.txt` |

## Bài 1 · Unit economics

1. **Per call:** A (Sonnet) $0.0100, B (Haiku) $0.0005, tức B **rẻ hơn 20×**.
   **Per resolved ticket:** A $0.1652, B $0.6486, tức B **đắt hơn 3.93×**.
   Tổng cost 100 ticket của B là $45.40, trong đó **human escalation $45.00 (99.1%)**: 30 ticket không giải quyết được × $1.50. Model chỉ tốn $0.20 và tool $0.20. Với A: model $3.00, tool $0.20, escalation $12.00 (8 ticket), chia cho 92 ticket resolved.
2. Gọi x là chi phí escalation mỗi ticket:
   (3.0 + 0.2 + 8x) / 92 = (0.2 + 0.2 + 30x) / 70 ⇒ **x ≈ $0.085**.
   Khi x < $0.085 thì B rẻ hơn per resolved ticket (x = 0: B $0.0057 so với A $0.0348). Khi x > $0.085 thì A rẻ hơn. Chi phí nhân viên thực tế cho một ticket gần như luôn cao hơn nhiều so với $0.085, nên trong thực tế A thắng.
3. "Requests served" hay "per token" chỉ đo **đầu vào**, không đo **kết quả**:
   - Bỏ qua retry và vòng lặp (B tốn 4 call/ticket, A tốn 3).
   - Bỏ qua tool cost.
   - Quan trọng nhất: bỏ qua chi phí bị đẩy sang người khi agent không giải quyết được. Khoản này không nằm trên hoá đơn LLM nên đội vận hành sẽ "tối ưu" bằng cách chuyển sang model rẻ, trong khi tổng chi phí cho mỗi vấn đề được giải quyết lại tăng gần 4×.
   - Đếm request còn "thưởng" cho agent lặp nhiều lần.

## Bài 2 · Visibility & attribution

1. Report (chỉ prod) trả lời: **acme $0.1320 (40.8%)**, lawfirm $0.1160 (35.8%), startup_x $0.0487 (15.1%), `(untagged)` $0.0270 (8.3%), tổng $0.3237.
   Tuy vậy, câu trả lời **chưa chắc chắn**:
   - `(untagged)` ($0.027, đến từ req-012: không có tag tenant, `team_id` = null) **lớn hơn** khoảng cách giữa acme và lawfirm ($0.016). Nếu khoản này thuộc về lawfirm thì lawfirm ($0.143) mới là tenant tốn nhất.
   - Nếu không lọc prod, `internal` (req-006, env dev, $0.15) sẽ đứng đầu, nên lọc theo env là bắt buộc.
   - req-010 không có tag tenant nhưng vẫn được gán cho lawfirm nhờ fallback sang `team_id`.

   Ngoài ra, 5.8% spend prod thiếu tag bắt buộc: req-007 thiếu `user_id`, req-008 thiếu `feature`.
2. Luật đề xuất ở gateway (LiteLLM):
   - **Ưu tiên tự điền:** gắn mỗi virtual key với metadata `tenant`, `env`, `default_feature`. Gateway tự điền tag còn thiếu từ key trước khi kiểm tra, nên request hợp lệ không bị chặn chỉ vì client quên tag. Job hệ thống dùng `user_id` dạng service account (ví dụ `svc_batch`). `model` luôn lấy được từ chính request.
   - **Chỉ chặn khi vẫn thiếu:** request prod còn thiếu `user_id` hoặc `feature` sau khi đã tự điền thì trả 400 với thông báo rõ ràng. Giá trị `feature` phải nằm trong allow-list của key, để chặn tag rác như `broken-tag`.
   - **Triển khai theo 2 pha:** 1–2 tuần đầu chạy *soft mode* (cho qua, gắn `(untagged)`, cảnh báo về owner của key, theo dõi `untagged_share`), sau đó mới bật *hard mode*. Cách này tránh chặn nhầm luồng hợp lệ chưa kịp cập nhật.
3. Nên bắt đầu bằng **showback**. Lý do: dữ liệu chưa sạch (8.3% spend không có tenant, 5.8% thiếu tag bắt buộc) và chưa có quy tắc chia chi phí dùng chung (system prompt, eval, môi trường dev). Chargeback ngay sẽ dẫn đến tranh cãi hoá đơn.
   **Rủi ro:** showback "không có răng". Tenant xem báo cáo nhưng không đổi hành vi, chi phí tiếp tục tăng.
   **Giảm rủi ro:** kèm budget và cảnh báo theo tenant, đặt mốc chuyển sang chargeback khi `untagged_share` dưới khoảng 1%.

## Bài 3 · Routing & cascade theo Pareto

1. Với gate 90%, ngưỡng được chọn là **0.6**: resolution 90.5%, escalate 17.4%, **$0.00199/resolved**. Gọi thẳng Sonnet: 98.3%, $0.00819/resolved. Như vậy cascade **tiết kiệm 75.6%** cost per resolved ticket.
   Đổi lại, resolution giảm từ 98.3% xuống 90.5%, chỉ vừa sát gate.
2. Với `human_cost_usd=1.5`, mọi ngưỡng cascade đều đắt hơn gọi thẳng Sonnet:
   - Ở ngưỡng 0.6: $0.1595/resolved so với Sonnet $0.0341.
   - Ngưỡng "tối ưu" qua gate nhảy lên **1.0** ($0.0345/resolved), nhưng vẫn đắt hơn Sonnet 1.2%. Đường Pareto chỉ còn đúng điểm 1.0.

   Lý do: mỗi ticket không được giải quyết tốn $1.50, gấp khoảng 190 lần một call Sonnet (trung bình $0.008) và khoảng 3.700 lần một call Haiku ($0.0004). Vì thế mỗi điểm phần trăm resolution đáng giá hơn rất nhiều so với tiền token tiết kiệm được, và tối ưu dịch hẳn về phía chất lượng: gọi Sonnet, bỏ cascade.
3. Khi `human_cost=0`, ngưỡng **1.0** cho $0.00860/resolved, cao hơn Sonnet trực tiếp ($0.00819). Quét mịn bước 0.01 cho thấy cascade bắt đầu đắt hơn từ **0.98**.
   Ở các ngưỡng này gần như 100% ticket bị escalate. Mỗi ticket **trả cả hai lần call**: Haiku ($0.40 cho 1.000 ticket) cộng Sonnet ($8.05), trong khi resolution không tăng (vẫn 98.3%, vì câu trả lời cuối là của Sonnet).
   Tổng quát: cost cascade ≈ c_H + e·c_S, chỉ rẻ hơn c_S khi tỉ lệ escalate e < 1 − c_H/c_S ≈ 95%.
4. Trước khi lên production cần kiểm thêm:
   - **Độ hiệu chỉnh (calibration) của confidence** trên traffic thật, vì phân phối có thể lệch so với tập giả lập.
   - **Khoảng tin cậy:** 90.5% đo trên 1.000 mẫu có CI 95% khoảng ±1.8 điểm phần trăm, nên có thể thật ra đang dưới gate 90%. Cần chọn ngưỡng có biên an toàn, ví dụ 0.7 (93.8%).
   - **Chia nhỏ theo phân khúc:** tenant, feature, ngôn ngữ, ticket khó. Gate tổng đạt chưa chắc từng phân khúc đều đạt.
   - **Latency và TTFT:** ticket bị escalate chịu thêm thời gian của 2 call, cần chạy qua gate SLO của bài 7.
   - **Nhãn và chi phí thật:** nhãn "đúng" phải do người kiểm, human cost phải là số thật thay vì giả định.
   - **Shadow/canary** với A/B trước khi rollout toàn bộ, kèm theo dõi drift liên tục.

## Bài 4 · Prompt caching

1. Hit rate hoà vốn: h = (w − 1)/(w − r).
   - **TTL 5 phút: 20.8%** với Sonnet (Haiku 21.7%).
   - **TTL 1 giờ: 51.3%** với Sonnet (Haiku 52.6%).

   Chỉ nên trả write premium 2× cho TTL 1 giờ khi khoảng cách giữa hai request dùng cùng prefix **thường dài hơn 5 phút nhưng ngắn hơn 1 giờ**. Ví dụ: tenant traffic thấp, giờ thấp điểm, agent chờ tool hay chờ người dùng lâu giữa các bước. Khi đó hit rate với TTL 5 phút tụt dưới 20.8%, còn TTL 1 giờ vẫn giữ được trên 51.3%. Nếu traffic đủ dày để TTL 5 phút luôn được làm mới thì TTL 1 giờ chỉ tốn thêm tiền.
2. Prefix cache khớp **từ token đầu tiên**. Khi order ID nằm ở đầu, khoá cache = (order, system, policy, tools) khác nhau với mỗi đơn. Chỉ khi cùng một đơn hỏi lại mới hit: mô phỏng cho **2 hit / 8 miss**, so với 9 / 1 khi đặt prefix ổn định lên trước.
   Mỗi lần miss vẫn phải **ghi** khoảng 8.000 token prefix với hệ số 1.25×. Ví dụ ở hit 20% (dưới mức hoà vốn 20.8%), cost là $0.02156/request, đắt hơn không cache ($0.0214). Đây chính là ứng viên +11% cost bị gate bài 7 loại.
3. Ở hit 80%, request còn $0.01004, trong đó output 500 token × $10/MTok = $0.005, tức **khoảng 50% cost** (trước khi cache chỉ khoảng 23%). Đòn bẩy tiếp theo là **giảm output**: giới hạn `max_tokens`, yêu cầu câu trả lời ngắn hoặc có cấu trúc, cắt bớt reasoning tokens. Sau đó là routing sang model rẻ hơn (cascade bài 3) và dùng Batch (−50%) cho luồng không cần realtime.
4. (Tuỳ chọn) Chưa chạy thí nghiệm trên llama.cpp. Kỳ vọng: layout "prefix ổn định trước" tái dùng KV cache của khoảng 8.000 token, nên TTFT thấp hơn rõ rệt. Layout "order ID lên đầu" phải prefill lại toàn bộ mỗi request.

## Bài 5 · Semantic-cache trap

1. Ở ngưỡng 0.85: **8 hit, 7 false hit, tức false-hit rate 88%**. Chỉ 1 hit đúng ("giao hàng chủ nhật").
   Hậu quả cho khách: nhận trạng thái hoặc hoàn tiền của **đơn người khác**, lộ danh sách đơn gắn với **số điện thoại người khác** (rò rỉ dữ liệu cá nhân), được báo sai hiệu lực mã giảm giá (SALE50 so với SALE20), dẫn đến cam kết sai, khiếu nại và rủi ro pháp lý.
2. Ở ngưỡng 0.95, hit rate về **0%**: cache vô dụng, chỉ còn chi phí embedding và lookup. Vấn đề gốc là điểm của near-miss (0.83–0.93) **chồng lên, thậm chí cao hơn** paraphrase (0.51–0.92). Ví dụ SALE50/SALE20 đạt 0.930, cao hơn mọi cặp paraphrase. Ở 0.90 vẫn còn 6/7 false hit.
   Không có ngưỡng nào tách được hai nhóm, vì khác biệt nằm ở vài ký tự quyết định nghĩa. Ngưỡng chỉ đổi qua lại giữa hit rate và độ an toàn. Có entity guard thì ở 0.85 còn 1 hit, 0 false; ở 0.80 được 3 hit, 0 false.
3. Entity guard (chỉ bắt từ có chữ số) bỏ sót:
   - **Phủ định:** "có" và "không", "được" và "không được".
   - **Ngày giờ viết bằng chữ:** "thứ hai" và "thứ ba", "hôm nay" và "ngày mai".
   - **Số viết bằng chữ:** "hai món" và "ba món".
   - **Tên riêng không có số:** Hà Nội và Đà Nẵng, tên sản phẩm, hạng thành viên.
   - **Ngữ cảnh cá nhân hoá:** cùng một câu nhưng khác user, nên đáp án khác.

   Ngược lại, guard cũng có thể **chặn nhầm** khi cùng một entity được viết khác nhau ("0903 123 456" và "0903123456"). Cần chuẩn hoá entity trước khi so.
4. Chưa đo được vì không có API key. Nhận định: embedding thật làm điểm paraphrase cao hơn (tốt), nhưng cũng "hiểu nghĩa" tốt hơn, nên **càng bỏ qua khác biệt chữ số**. Hai câu chỉ khác mã đơn sẽ có similarity gần 0.97–0.99, cao hơn cả paraphrase. Vì vậy bẫy near-miss **nặng thêm**: tăng ngưỡng càng vô ích, entity guard (hoặc tách entity ra khỏi khoá cache) càng bắt buộc.

## Bài 6 · Log sampling

1. Volume giảm từ 50.000 xuống 8.538 log, tức **5.9×**. Cost log (1M log/ngày, 4 KB/log) giảm từ $2.10 xuống $0.36 mỗi ngày.
   Mức này thấp hơn "10–100×" vì:
   - **11.3% trace (567) thuộc diện phải giữ** (có WARN 5%, ERROR 2%, chậm 3%, đắt 1%). Các trace này giữ đủ 10 log, tức 5.670 log, chiếm 66% số log được giữ.
   - Mỗi trace chỉ có 10 log, trong đó 6 là INFO (giữ 10%).

   Riêng các trace bình thường thì giảm từ 44.330 xuống 2.868 log, tức khoảng 15×. Ở production với tỉ lệ bất thường thấp hơn và nhiều DEBUG hơn, mức giảm sẽ đạt 10–100×.
2. Dùng chung `bucket(trace_id)` thì **một trace được giữ hoặc bỏ trọn vẹn và nhất quán**. Nếu trace được chọn, giữ đủ mọi INFO của nó; tập DEBUG giữ lại (bucket < 0.01) là tập con của tập INFO (bucket < 0.10). Nhờ đó dựng lại được toàn bộ đường đi của một request.
   Tung đồng xu riêng cho từng log sẽ cho 10% log rời rạc của **mọi** trace, không trace nào đầy đủ để debug. Hash theo trace_id còn mang tính xác định: mọi service tự đưa ra cùng một quyết định mà không cần phối hợp.
3. Head sampling quyết định **lúc trace bắt đầu**, khi chưa biết trace sẽ chậm, đắt hay lỗi. Vì vậy nó chỉ giữ ngẫu nhiên khoảng 10% các trace chậm hơn 10s hoặc cost trên $1, tức **mất khoảng 90% đúng những trace quan trọng nhất** cho debug và FinOps. Tail sampling phải buffer đến khi trace kết thúc mới quyết định được.
4. Cách chỉnh policy mà không vỡ ngân sách log:
   - Giữ một **baseline đồng đều nhỏ** của trace bình thường, đầy đủ mọi level (ví dụ 1% bucket, cả DEBUG).
   - **Lấy mẫu phân tầng** theo feature hoặc tenant, để feature ít traffic vẫn có mẫu.
   - Tính **metrics và aggregate từ 100% trace trước khi sample** (latency, token, cost theo feature), vì rẻ hơn log rất nhiều.
   - Đặt **trần volume** (logs/s), vượt trần thì tự giảm tỉ lệ INFO.
   - Cho phép **bật tạm thời** tỉ lệ cao hơn cho một tenant hay feature đang debug (feature flag, có hạn).
   - Đẩy phần còn lại vào **archive rẻ** (object storage, retention ngắn, rehydrate khi cần) thay vì index.

## Bài 7 · Cut-validation gate

Kết quả chạy:

| Ứng viên | Cost | Kết quả |
|---|---:|---|
| Cascade ngưỡng 0.6 | −76% | **PASS** (exit 0) |
| 100% Haiku | −94% | FAIL: `eval_below_min`, `eval_regression` |
| Scale-to-zero | −17% | FAIL: `latency_p95`, `ttft_p95` |
| Order ID lên đầu | +11% | FAIL: `no_savings` |

1. Rẻ nhất là **100% Haiku**: $0.00049/resolved, −94%. Nó bị loại vì eval 0.818 < 0.90 (`eval_below_min`) và giảm 0.102 so với baseline, vượt mức cho phép 0.02 (`eval_regression`). Rẻ per call nhưng sai nhiều, và chi phí bị đẩy sang người như ở bài 1.
2. Eval giữ nguyên 0.92, nhưng **p95 TTFT 8.900 ms** (SLO 800 ms) và p95 latency 9.400 ms (SLO 4.000 ms). Nguyên nhân là 2/20 request dính cold start (8.900 và 9.300 ms). Với nearest-rank trên 20 mẫu, p95 là giá trị thứ 19, nên chỉ cần 2 cold start là trượt.
   Cách giữ phần lớn khoản tiết kiệm 17% mà vẫn qua SLO:
   - **Scale-to-one thay vì scale-to-zero:** giữ 1 replica ấm ban đêm (min_replicas = 1). Chi phí 1 GPU ban đêm nhỏ hơn nhiều so với tiết kiệm của các replica còn lại.
   - Hoặc **spillover sang API (Sonnet)** trong lúc replica đang khởi động, kèm **pre-warm theo lịch** trước giờ traffic tăng.
   - Thêm snapshot hoặc cache weights trên NVMe để rút ngắn cold start.
3. Một lần "cắt" mà cost không giảm nghĩa là chỉ thêm rủi ro và độ phức tạp, không có lợi ích, và thường là dấu hiệu **cấu hình sai**. Ứng viên order ID lên đầu là ví dụ: cache gần như không bao giờ hit nhưng vẫn trả write premium, nên +11%. Gate phải chặn cả trường hợp cost bằng nhau (`>=`): mọi thay đổi đều phải chứng minh được khoản tiết kiệm đo được. Nếu không, các "tối ưu" hỏng sẽ âm thầm lọt vào production.
4. Vị trí gắn script:
   - **Required check trong CI** cho mọi PR thay đổi cấu hình router, ngưỡng cascade, prompt hay template, model và cấu hình serving. Script đọc kết quả eval và load test của ứng viên so với baseline, exit 1 thì không merge được.
   - Chạy lại trong **pipeline deploy trước khi promote canary** lên 100%.
   - Chạy **định kỳ hằng đêm** trên traffic thật để phát hiện drift.

   Quyền override: không giao cho người tạo thay đổi. Cần **hai người** cùng duyệt, là owner sản phẩm hoặc kỹ thuật của feature và FinOps hoặc SRE lead. Override phải ghi lý do và thời hạn hết hiệu lực, có audit log. File `slo.json` đặt dưới CODEOWNERS để không ai tự nới ngưỡng.
