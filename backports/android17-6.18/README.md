# Bộ thử nghiệm tapas / topaz · ACK 6.18.39

Nhánh chứa bộ **patch cho ACK**, thư mục gốc repo vẫn là donor Linux 7.4. Chỉ áp dụng patch trên checkout kernel/common đúng commit. Không build thư mục gốc 7.4 để kiểm tra ACK.

Đọc [báo cáo kỹ thuật](tapas-ack618-audit-vi.md) trước. Các patch là bản thử để review trong nhánh riêng. Chưa có DTB hoàn chỉnh, target Kleaf cho board, initramfs, shim, modules 6.18 hoặc image flash được. Bộ công cụ không tự chạy adb/fastboot. Không ghi vào thiết bị.

## Kiểm tra lại trên host Linux

Dùng Python 3.10 trở lên, Git, Bash, repo và môi trường build ACK trên Linux. Từ thư mục chứa README này, kiểm tra toàn vẹn và chạy test parser.

```bash
sha256sum -c SHA256SUMS
python3 -B test_images.py -v
```

### Khi đã có checkout kernel/common sạch

```bash
python3 check_ack.py /duong/dan/ack/common
```

Công cụ so HEAD với `2f3e382098ef130bec6414b2defdd53252d32848`, đối chiếu Git blob ID của 47 file trong snapshot và kiểm tra context năm patch ở thư mục tạm. Mã 2 báo sai revision hoặc khác bộ file đã đối chiếu. Mã 0 chỉ cho biết đúng bộ file và qua phép kiểm tra patch. Thêm `--config /duong/dan/den/.config` để xem các lựa chọn quan trọng từ config đã resolve. `unset/unknown` không tự chứng minh driver không tồn tại. Không dùng gki_defconfig thay .config để kết luận.

### Khi cần tạo baseline vanilla

```bash
bash build-vanilla.sh "$HOME/tapas-ack618-clean"
```

Script cần thư mục đích mới, nguồn tải Google và dung lượng cho checkout cùng bản build. Phải có lệnh `repo` trên PATH. Script gắn SHA riêng cho kernel/common, giữ nhánh manifest chính thức cho toolchain và ghi `resolved-manifest.xml` để chốt các dependency sau khi sync. Máy 8 GB nên bắt đầu với số job thấp, script dùng hai job. Không chạy lệnh này bên trong cây 7.4 đang dùng. Script không áp dụng patch, không đóng gói boot cho điện thoại. Đã kiểm tra cú pháp Bash. Chưa xác minh sync hoặc build trong môi trường có đầy đủ Kleaf.

Xem [tài liệu build kernel AOSP](https://source.android.com/docs/setup/build/building-kernels). Giữ nguyên thẻ GKI vanilla để so sánh với nhánh riêng. Để xác minh một bản GKI phát hành cụ thể cần pin thêm manifest build tương ứng, toolchain và artifacts cùng build ID.

## Năm patch nguồn

Nguồn chuyển đổi chính là [sm6225-tapas-integrated](https://github.com/hochoacohai8a5-hue/Linux-for-redmi-note-12-4G-7.4/tree/4f4db171a2005d7e3078343c7599fce8e6b9d740). Đích là [ACK 6.18.39](https://android.googlesource.com/kernel/common/+/2f3e382098ef130bec6414b2defdd53252d32848). Giữ nguyên giấy phép và thông tin bản quyền trong các file chuyển xuống. Đây là unified diff dùng với git apply, không dùng git am. Không có commit hoặc chữ ký tác giả giả lập.

| Patch | Phạm vi và giới hạn |
|---|---|
| 0001 | TLMM, binding, Makefile, Kconfig. Khai báo rõ `intr_target_reg = 0x8 + 0x1000 * id`. [7.4 dùng fallback](https://github.com/hochoacohai8a5-hue/Linux-for-redmi-note-12-4G-7.4/blob/4f4db171a2005d7e3078343c7599fce8e6b9d740/drivers/pinctrl/qcom/pinctrl-msm.c#L100-L116) còn [ACK đọc trực tiếp theo offset](https://github.com/aosp-mirror/kernel_common/blob/2f3e382098ef130bec6414b2defdd53252d32848/drivers/pinctrl/qcom/pinctrl-msm.c#L85-L102). Giữ danh sách GPIO reserved của donor, cần kiểm chính xác trên BOM. |
| 0002 | Delta PLL chung giữa merge base `6628e7d4c6b25c8d18f1345e3a20d21829aae7e4` và donor. Liên quan Trion/Lucid FSM và Zonda. Có ảnh hưởng ngoài SM6225, phải review độc lập và xác minh rate, lock, dynamic update và các consumer khác trước khi tích hợp. Chỉ dành cho nhánh thử, chưa đề nghị merge. |
| 0003 | GCC SM6225, header ID, binding và Kconfig. Kiểm tra parent, GDSC, PLL, reset, gate luôn bật và đối chiếu với stock. Cùng 0001 không tự bật theo ARCH_QCOM trong ACK. Cần cấu hình tường minh `CONFIG_SM_GCC_6225` và `CONFIG_PINCTRL_SM6225` với đủ dependency. |
| 0004 | Match `qcom,sm6225-qmp-ufs-phy` theo bảng `sm8150_ufsphy_cfg` trong donor và hai vị trí trong binding. Kiểm tra giới hạn gear và rail riêng. Không thay đường ICE, không chứng nhận crypto. |
| 0005 | Thêm FT3518, binding FT3519 với fallback FT3518 và kiểm tra slot. Giữ dữ liệu FT5452 riêng. Phải xác minh IC thật và scale tọa độ. Không thay firmware touch. |

Kiểm tra trước trên checkout riêng chưa sửa.

```bash
KIT="$PWD"
COMMON="$HOME/tapas-ack618-clean/common"
git -C "$COMMON" apply --check --whitespace=error-all "$KIT"/patches/*.patch
```

Trên một worktree thử riêng ở đúng commit, sau khi review các diff, cú pháp áp dụng là `git -C "$LAB" apply --index "$KIT"/patches/*.patch` với `LAB` trỏ đến kernel/common thử nghiệm. Không chạy lên nhánh vanilla hoặc cây 7.4. Cần chuẩn bị target device và cấu hình driver trước khi có thể đánh giá compile. Chỉ qua build GKI mặc định có thể bỏ sót toàn bộ mã chưa bật.

## Kiểm tra image offline

Đầu vào là thư mục chứa file thường như `boot.img`, `vendor_boot.img`, `init_boot.img` hoặc biến thể có hậu tố slot. Giải nén gói fastboot hoặc trích payload trước. Dùng các thư mục mới, không nằm trong thư mục đầu vào. Chỉ dùng ảnh từ nguồn tin cậy. Không đưa userdata, metadata thật, key blob hay PIN vào bộ test.

```bash
python3 inspect_images.py /duong/dan/miui/images ./report-miui
python3 inspect_images.py /duong/dan/hyperos/images ./report-hyperos
diff -ru --exclude='*.bin' --exclude='*.img' report-miui report-hyperos
```

- Công cụ tính SHA-256 cho các ảnh chọn lọc, đọc boot/vendor_boot v3 và v4, tách kernel, ramdisk, DTB, bootconfig và bảng fragment. Đọc newc hoặc crc cpio dạng raw, gzip hoặc LZ4 khi có lệnh `lz4`. Chỉ chép các file văn bản fstab và modules đã chọn. Không tạo symlink hoặc thực thi nội dung ramdisk.
- `report.json` ghi cảnh báo và image thiếu trong thư mục đầu vào. Trạng thái thiếu chưa nói lên partition có tồn tại trong super. Không có trình giải nén OTA, lpunpack, đọc EROFS hay phân tích DTBO tích hợp. Đối với super, dùng thêm lpdump/lpunpack trên bản raw phù hợp trước khi diff modules bên trong.
- Có `avbtool` thì ghi kết quả info_image cho vbmeta. Có `lpdump` thì ghi thông tin super. Kiểm tra exit code trong JSON. Đọc descriptors chưa phải xác minh chữ ký. Mỗi boot-class image giới hạn 256 MiB, ramdisk giải nén giới hạn 256 MiB mỗi fragment. Parser phục vụ kiểm kê, không dùng để xác nhận ảnh có thể boot.
- Chỉ chia sẻ file đã rà soát vì cmdline, bootconfig và báo cáo có thể chứa định danh riêng của thiết bị.

## Kiểm kê và trạng thái kiểm thử

- `evidence/modules-5.15.csv` lưu 321 basename và dòng xuất hiện trong bốn danh sách. Không gán 321 driver phải viết mới.
- `evidence/donor-7.4.csv` có 147 đường dẫn của GitHub compare từ merge base. Không được dùng làm danh sách đầy đủ cho backport. Patch 0005 là ví dụ khác biệt đã có ở nền 7.4.
- `evidence/sources.tsv` ghi SHA của 47 blob ACK và 31 blob donor dùng cho phép đối chiếu. `evidence/patch-check.txt` ghi kiểm tra áp dụng và hoàn tác trên tập file đích, parse YAML và đối chiếu tên các hằng GCC. `evidence/check-subset.txt` ghi lần thử với tập con không có Git HEAD, mã 2 theo thiết kế.
- `evidence/image-tests.txt` ghi test ảnh tổng hợp cho boot v3/v4, vendor v4 nhiều fragment, dữ liệu cắt ngắn, phân tách output và từ chối ghi đè. Chưa thử trên ROM Xiaomi thật hoặc LZ4 thực tế. Chưa chạy dt_binding_check/dtbs_check, build kernel, kiểm tra KMI hay boot trên máy.

Lịch sử phiên bản nằm ở phần đầu báo cáo. Bản phát hành nghiên cứu ngày 23/12/2026.
