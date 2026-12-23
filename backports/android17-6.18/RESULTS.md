# Trạng thái backport ACK 6.18.39 trên SM6225

Xem [kết quả sau 10 patch](DISPLAY.md) và [log thử driver hiển thị](evidence/display-run.txt). Các số liệu bên dưới thuộc mốc 0001–0006 trước khi thêm DISPCC, GPUCC, DPU, DSI và M7.

## Mốc nền trước khi port màn hình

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

## Kết quả bản dùng DWARF5

[Bản dwarf-image](evidence/dwarf-run.txt) đạt 80 điều kiện cấu hình. Cả 17.666 dòng trong vmlinux.symvers có CRC khác 0. Bốn cảnh báo modpost của bản nhẹ đã hết khi bật lại DWARF5 và GENDWARFKSYMS. Bản này cũng khởi động tới PID 1 trực tiếp và qua shim trên QEMU. Cả hai bản dùng Clang 19.1.7, giữ WERROR, tắt Rust và BTF. Dùng bản DWARF5 cho lần thử tiếp theo trên host. Chưa có kết quả build bằng toolchain phát hành ACK.

| Export | CRC bản nhẹ | CRC DWARF5 |
|---|---|---|
| cpufreq_frequency_table_verify | 0 | 0x247df09f |
| inet_rcv_saddr_equal | 0 | 0x722369bc |
| inet_sk_get_local_port_range | 0 | 0xf42d668a |
| inet_csk_get_port | 0 | 0xa6d1a538 |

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

## Thử biên dịch bốn driver ở dạng module ngoài cây

Sau khi build Image, chạy `bash module-probe.sh COMMON OUT THU_MUC_MOI` từ thư mục kit. Mục tiêu là liệt kê phụ thuộc của cùng mã nguồn khi biên dịch với `-DMODULE`. Không chạy insmod, modprobe hay modules_install. Bốn driver đã nằm sẵn trong Image. Nạp lại các bản này sẽ gây xung đột.

Bài thử chỉ có bảng export của vmlinux. Kbuild báo thiếu `Module.symvers` tổng khi chưa build toàn bộ module in-tree. Script truyền `vmlinux.symvers` qua `KBUILD_EXTRA_SYMBOLS` và kiểm tra trực tiếp phần `__versions` của từng ELF với CRC do bản kernel đó cung cấp. Không hạ lỗi unresolved symbol thành cảnh báo. Không sử dụng kết quả này như chứng nhận KMI của Google.

| Driver | Số import ngoài module | Bản ghi phiên bản gồm cả module_layout |
|---|---:|---:|
| pinctrl-sm6225 | 3 | 4 |
| gcc-sm6225 | 21 | 22 |
| phy-qcom-qmp-ufs | 40 | 41 |
| edt-ft5x06 | 66 | 67 |

Hai cấu hình cho [cùng kết quả](evidence/module-probe.txt) về tên import và số bản ghi khớp với từng vmlinux. Có 119 tên import khác nhau, 20 tên không xuất hiện trực tiếp khi hợp các file dưới [gki/aarch64/symbols](https://android.googlesource.com/kernel/common/+/2f3e382098ef130bec6414b2defdd53252d32848/gki/aarch64/symbols). Trong số đó có `msm_pinctrl_probe`, 18 symbol từ các phụ thuộc clock của GCC và `__stack_chk_guard`. Danh sách này chỉ là phép so khớp tên tĩnh. Cần phân biệt symbol do các module vendor khác cung cấp, symbol từ vmlinux, phần phụ thuộc do toolchain tạo và KMI thực của bản phát hành. Không đề xuất thêm hàng loạt symbol vào GKI.

Bước phù hợp cho đường GKI là kiểm tra tập module cung cấp pinctrl-msm, qcom clock common và PLL, thứ tự nạp ở ramdisk và symbol còn lại với toolchain ACK. Kiểm tra độc lập patch PLL vì nó thay đổi driver dùng chung cho các SoC khác.

## Trước khi thử máy

1. Xác minh DTB và memory banks cuối cùng ABL cung cấp, vị trí tải cùng toàn bộ carveout, vùng hiển thị trên đúng biến thể. [Công cụ chỉ đọc và bài thử QEMU](ram/README.md) không tự sửa DT.
2. Tách bài thử RAM khỏi dữ liệu máy. Kiểm tra đường log đầu tiên và PID 1 trước khi thử UFS. Không dùng payload QEMU, không flash và không nạp .ko 5.15.
3. Chỉ sau khi probe nguồn, clock, interconnect, SMMU và UFS ổn định mới xác minh Android init, HAL và FBE. [Báo cáo ban đầu](tapas-ack618-audit-vi.md) giữ nguyên phân tích phần còn thiếu của TWRP.
