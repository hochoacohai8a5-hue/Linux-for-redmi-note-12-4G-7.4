# Trạng thái backport ACK 6.18.39 trên SM6225

Ngày kiểm tra 23/12/2026. Kernel nguồn [android17-6.18 tại 2f3e382098ef](https://android.googlesource.com/kernel/common/+/2f3e382098ef130bec6414b2defdd53252d32848). Donor [nhánh tích hợp 7.4 tại 4f4db171a200](https://github.com/hochoacohai8a5-hue/Linux-for-redmi-note-12-4G-7.4/tree/4f4db171a2005d7e3078343c7599fce8e6b9d740). Mốc này kiểm tra Kbuild, cấu trúc DTB và userspace tối giản trên máy ảo.

| Bài thử | Kết quả | Phạm vi |
|---|---|---|
| Checkout sạch và áp dụng 6 patch | Đạt | 47 blob ACK ban đầu trùng, git apply với kiểm tra whitespace thành công |
| [Kbuild cấu hình nhẹ](evidence/kbuild-objects.txt) | 79 yêu cầu Kconfig, 9 object ELF64 AArch64 | Có cả TLMM, GCC, PLL, UFS PHY, touch. Không xác nhận probe |
| [Image liên kết](evidence/kbuild-image.txt) | 37.415.424 byte, cần 38.141.952 byte kể cả BSS | Header arm64 4 KiB, offset 0, flags 0xa. Còn 4 CRC bằng 0 trong cấu hình nhẹ |
| [QEMU TCG](evidence/qemu.txt) | Vào `/init` trực tiếp và qua shim | QEMU 10.0.13 virt với DT riêng của máy ảo, không có SM6225 hay Android userspace |
| DTB chẩn đoán | 64.782 byte tapas, 64.786 byte topaz | DTC và kiểm tra thuộc tính đạt. Còn 17 thông báo schema mỗi board |
| Handoff trên máy | Chưa đạt | Chưa có FDT đã được ABL sửa, địa chỉ tải đã đo và cơ chế bàn giao dựa trên dữ liệu máy |
| GKI và Android | Chưa đạt | Chưa build Kleaf, chưa so KMI với bản phát hành, chưa boot Android 17 hay chạy TWRP |

## Hai vấn đề phát hiện lúc build

**Phiên bản symbol.** Cấu hình nhẹ tắt debug info làm Kconfig dùng `GENKSYMS`. modpost báo không tạo phiên bản cho bốn export. `inet_csk_get_port` nằm trong [danh sách Qualcomm](https://android.googlesource.com/kernel/common/+/2f3e382098ef130bec6414b2defdd53252d32848/gki/aarch64/symbols/qcom). `dwarf-image` dùng [DWARF module versioning](https://docs.kernel.org/kbuild/gendwarfksyms.html) theo gki_defconfig. Có CRC vẫn cần đối chiếu KMI phát hành và build lại module riêng cho 6.18. Không chuyển .ko từ 5.15.

**USB PHY.** [DTS Khaje](https://github.com/xiaomi-6225-AD/android_kernel_xiaomi_sm6225-devicetrees/blob/c262319f01ff41f33d942f057d2e04ca1f6e79d8/qcom/khaje-usb.dtsi#L116-L135) ghi VDD, VDDA18 và VDDA33 lần lượt là L4A, L12A và L15A. [Cấu hình regulator](https://github.com/xiaomi-6225-AD/android_kernel_xiaomi_sm6225-devicetrees/blob/c262319f01ff41f33d942f057d2e04ca1f6e79d8/qcom/khaje-regulator.dtsi#L27-L93) đặt điện áp khởi tạo 0,88 V, 1,8 V và 3,08 V. [Driver ACK](https://android.googlesource.com/kernel/common/+/2f3e382098ef130bec6414b2defdd53252d32848/drivers/phy/qualcomm/phy-qcom-snps-femto-v2.c) yêu cầu ba tên nguồn khác với DT donor. [Binding](https://android.googlesource.com/kernel/common/+/2f3e382098ef130bec6414b2defdd53252d32848/Documentation/devicetree/bindings/phy/qcom,usb-snps-femto-v2.yaml) mô tả `vdda-pll` là nguồn VDD. Patch 0006 sửa phandle theo ánh xạ dưới đây. Chưa đo điện áp hay xác nhận biến thể PHY trên điện thoại.

| Supply ACK | Phandle | Tên Khaje |
|---|---|---|
| vdda-pll | pm6125_l4 | VDD |
| vdda18 | pm6125_l12 | VDDA18 |
| vdda33 | pm6125_l15 | VDDA33 |

## Kiểm tra schema

Đã kiểm tra bằng dtschema 2026.12. Bốn binding thêm hoặc sửa qua dt-doc-validate. Đợt đầu có [25 thông báo mỗi board](evidence/dt-before.txt). Sau khi sửa nguồn USB, tên nhóm pin UART3, thuộc tính clocks của Wi-Fi và bỏ hai thuộc tính giới hạn dòng UFS PHY không thuộc binding ACK, còn [17 thông báo mỗi board](evidence/dt-validate.txt). Kết quả tính theo số dòng chẩn đoán chính của dt-validate. Không tính phần diễn giải và không gộp lỗi trùng nguyên nhân. Khi dựng schema, dt-mk-schema bỏ qua `firmware/gunyah-cma-mem.yaml` do lỗi parse của file có sẵn trong ACK. Không tuyên bố dtbs_check sạch.

| Nút | Số thông báo mỗi board | Việc cần xử lý |
|---|---:|---|
| USB HS PHY | 3 | ACK nhận clock cfg_ahb tùy chọn, binding chỉ nhận ref. Giữ clock có trong DTS Khaje, kiểm tra thứ tự và việc bật clock trước khi đụng thanh ghi PHY |
| UFS host | 3 | Đối chiếu lane RX thứ hai và vị trí ice_core_clk với binding SM6115 trước khi bật UFS |
| SDHCI | 1 | Đối chiếu compatible của SM6225 |
| SMMU đồ họa | 2 | Kiểm tra số lượng và tên clock |
| IMEM | 3 | Đối chiếu syscon, vùng IMEM và tên node con, tránh tự đổi địa chỉ |
| IPA, CCI | 2 | Kiểm tra thuộc tính sram của IPA và compatible CCI |
| Venus | 3 | Kiểm tra compatible và số stream ID IOMMU, không tự thêm stream để qua schema |

Chạy `bash check-bindings.sh COMMON OUT THU_MUC_MOI` trên checkout đã áp dụng patch và đã build DTB. Script trả mã 1 khi còn chẩn đoán. Đọc cả schema.log và results.log. Mã thoát thành công của riêng dt-validate chưa đủ để kết luận.

## Trước khi thử máy

1. Xác minh DTB và memory banks cuối cùng ABL cung cấp, vị trí tải cùng toàn bộ carveout, vùng hiển thị trên đúng biến thể. [Công cụ chỉ đọc và bài thử QEMU](ram/README.md) không tự sửa DT.
2. Tách bài thử RAM khỏi dữ liệu máy. Kiểm tra đường log đầu tiên và PID 1 trước khi thử UFS. Không dùng payload QEMU, không flash và không nạp .ko 5.15.
3. Chỉ sau khi probe nguồn, clock, interconnect, SMMU và UFS ổn định mới xác minh Android init, HAL và FBE. [Báo cáo ban đầu](tapas-ack618-audit-vi.md) giữ nguyên phân tích phần còn thiếu của TWRP.
