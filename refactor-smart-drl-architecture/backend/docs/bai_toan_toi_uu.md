# BÀI TOÁN TỐI ƯU LỘ TRÌNH RÈN LUYỆN (LL-ĐRL)

Tài liệu này lượng hóa bài toán tối ưu của **Smart DRL Assistant** theo góp ý của
giảng viên: xác định rõ biến đầu vào, hàm mục tiêu, ràng buộc, giải thuật, cách
quy đổi chi phí thành con số, và cơ chế dự đoán cho hoạt động mới.

---

## 1. Tên bài toán (đã đặt)

- **Tiếng Việt:** *Bài toán Lập lịch Tối ưu Hệ thống Rèn luyện (LL-ĐRL)*
- **Tiếng Anh:** *Optimized Training-Credit Scheduling Problem (OTCSP)*
- **Phân lớp:** Bài toán chọn lọc & sắp xếp chuỗi hoạt động đa ràng buộc
  (Multi-Constrained Sequence Selection / Resource-Constrained Activity
  Sequencing with Dropout — **RCAS-D**).

> Bản chất: từ tập hoạt động ứng viên, chọn tập hợp và thứ tự tham gia sao cho
> tổng điểm rèn luyện kỳ vọng là cực đại, thoả mãn ràng buộc thời gian, xung đột
> lịch học, trần điểm từng tiêu chí và ngân sách thời gian/công sức của sinh viên.

---

## 2. Biến quyết định

- $x_i \in \{0,1\}$: hoạt động $i$ có được chọn vào lịch cá nhân hay không.
- $y_{ij} \in \{0,1\}$: hoạt động $j$ có ngay sau $i$ trong lộ trình
  (tương ứng một cạnh di chuyển giữa hai hoạt động).

## 3. Thông số đầu vào (đã số hóa)

| Ký hiệu | Ý nghĩa |
|---|---|
| $s_i$ | Điểm ĐRL kỳ vọng (trung vị khoảng ước lượng) của hoạt động $i$ |
| $t_i$ | Chi phí thời gian (phút) = thời lượng + đệm + di chuyển từ cơ sở nhà |
| $\tau_{h\to c}$ | Thời gian di chuyển từ cơ sở nhà đến cơ sở $c$ của hoạt động |
| $d_i$ | Độ khó (thang 1–5) suy từ loại hình hoạt động |
| $\text{cap}_c$ | Trần điểm còn lại của tiêu chí $c$ (= max − điểm hiện có) |
| $B_T$ | Ngân sách thời gian/kỳ (phút) — ràng buộc mềm |
| $C$ | Ngân sách công sức (= $\sum d_i$) — ràng buộc mềm |
| $\lambda_T,\lambda_D,\lambda_\tau$ | Trọng số đánh đổi thời gian / độ khó / khoảng cách |

**Trọng số mặc định** (chỉnh được trên giao diện, tab *Lộ trình*):
$\lambda_T = 0.010$ đ/phút · $\lambda_D = 0.020$ đ/phút di chuyển ·
$\lambda_\tau = 0.30$ đ/đơn vị độ khó · đệm 15 phút ·
$B_T = 1200$ phút/kỳ · $C = 40$.

## 4. Hàm mục tiêu

$$
\max\; Z = \sum_i s_i\,x_i
\;-\;\lambda_T\!\sum_i t_i\,x_i
\;-\;\lambda_D\!\sum_i d_i\,x_i
\;-\;\lambda_\tau\!\sum_i \tau_{h\to c(i)}\,x_i
$$

**Ý nghĩa:** cực đại tổng điểm kỳ vọng, đồng thời **lượng hóa và gánh** các chi
phí đánh đổi (thời gian tham gia, độ khó, khoảng cách di chuyển) vào cùng một hàm
mục tiêu có trọng số — thay vì chỉ đếm điểm. So sánh:

- *Cực đại điểm (gross):* chỉ cộng $s_i$ → nhiều điểm nhưng có thể tốn thời gian/xa.
- *Tối ưu chi phí (net):* cộng $s_i$ trừ chi phí → chọn hoạt động "đáng" nhất.

## 5. Ràng buộc

1. **Tính khả thi thời gian (DAG):** nếu chọn $y_{ij}$ thì
   $\text{kết\_thúc}_i + \tau_{ij} + \text{đệm} \le \text{bắt\_đầu}_j$.
   Cạnh chỉ nối các hoạt động kịp di chuyển (Nguyễn Văn Cừ ↔ Linh Trung = 45 phút).
2. **Trần điểm tiêu chí:** $\sum_{i\in c} s_i\,x_i \le \text{cap}_c$ với mọi tiêu chí.
3. **Không trùng giờ học chính khóa CTĐB** (loại trước khi dựng đồ thị).
4. **Ngân sách mềm:** $\sum_i t_i\,x_i \le B_T$; $\sum_i d_i\,x_i \le C$.
5. Mỗi hoạt động chỉ tham gia một lần: $x_i \in \{0,1\}$.

## 6. Giải thuật

**Quy hoạch động trên đồ thị có hướng không chu trình (DP-DAG)** kết hợp cắt tỉa
theo trần điểm tiêu chí; so sánh với *đường đi dài nhất* (`nx.dag_longest_path`)
thuần NetworkX.

- Đồ thị: đỉnh = hoạt động hợp lệ; cạnh $u\to v$ nếu kịp di chuyển.
- DP tôn trọng trần điểm → không vượt quy chế (khác với longest-path thuần).
- Độ phức tạp: $O(N\cdot(N+E))$, $N$ hoạt động, $E$ cạnh khả thi.
- Phần "tối ưu chi phí" dùng heuristic tham lam giá trị ròng minh bạch, dễ giải thích.

## 7. Điểm kỳ vọng & dự đoán hoạt động MỚI

- Hoạt động **đã có thông tin:** điểm là khoảng ước lượng 3–5đ (trung vị 4đ), vì
  bài đăng trường không công bố điểm chính thức.
- Hoạt động **MỚI / chưa công bố:** dùng mô hình dự đoán tuyến tính theo đặc trưng
  (loại hình, đơn vị tổ chức, thời lượng, có đăng ký). Hệ số công khai trong
  `score_estimate.PREDICT_COEF`:

  $$
  \text{mid} = \text{base} + \text{type\_boost} + \text{organizer\_boost}
  + \min(\text{per\_60min}\cdot\tfrac{\text{duration}}{60},\ \text{cap})
  + \text{has\_registration}
$$
  Khoảng: $\min = \max(0,\text{mid}-1)$, $\max = \text{mid}+1$.

  *Ví dụ:* "Hội thi Olympic Tin học" → 6–8đ, độ khó 5/5.

## 8. Tại sao cách chọn này hợp lý?

Việc chọn hoạt động điền vào lịch cá nhân là hợp lý vì ta **cực đại hoá tổng điểm
rèn luyện kỳ vọng** (mục tiêu ĐRL) ĐỒNG THỜI **lượng hóa và gánh các chi phí đánh
đổi** (thời gian, khoảng cách giữa cơ sở, độ khó) vào cùng một hàm mục tiêu có
trọng số. Mọi con số đều hiển thị trên giao diện (tab *Lộ trình*) để người dùng
thấy cơ sở của gợi ý và tự điều chỉnh trọng số theo mức độ bận/rảnh.

---

*Xem mã nguồn: `drl/optimization_problem.py`, `drl/score_estimate.py`
(``predict_new_activity``), `drl/config.py` (``COST_PARAMS_DEFAULT``).*
