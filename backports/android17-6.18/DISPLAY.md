# Màn hình Redmi Note 12 4G trên ACK 6.18.39

**Mốc ngày 23/12/2026.** Đã biên dịch và liên kết driver vào Image arm64. Kernel vào PID 1 trên QEMU ở cả hai cách nạp. Chưa có log probe từ điện thoại. Chưa xác nhận hiển thị, 120 Hz, tăng tốc 3D hoặc Android 17 trên kernel này.

[Log build, QEMU và module](evidence/display-run.txt) · [Đối chiếu từng file bằng Git blob ID](evidence/display-sources.tsv) · [Chẩn đoán DT](evidence/display-dt.txt)

## Đối chiếu nguồn

- [Nura Wiki cho tapas](https://wiki.nura.eco/wiki/Xiaomi_Redmi_Note_12_%28xiaomi-tapas%29) ghi nhận màn hình, cảm ứng, UFS và 3D hoạt động ở cây Nura. Trang được sửa ngày 12/12/2026. Đây là thông tin của dự án Nura. Các kết quả trên ACK bên dưới được đo riêng.
- [Nhánh sm6225-tapas tại 34e6dce78458](https://github.com/hochoacohai8a5-hue/Linux-for-redmi-note-12-4G-7.4-2026/tree/34e6dce784580873bd55ab101d9e582812566c34) có Makefile ghi 7.4.0-rc1. Hai DTS đều dùng [sm6225-xiaomi-common.dtsi](https://github.com/hochoacohai8a5-hue/Linux-for-redmi-note-12-4G-7.4-2026/blob/34e6dce784580873bd55ab101d9e582812566c34/arch/arm64/boot/dts/qcom/sm6225-xiaomi-common.dtsi). Cả hai khai báo MSM ID 518, 0x10000. Board ID tương ứng là 0x20022, 0 và 0x30022, 0.
- [Nhánh experimental tại 9a550b3ae28f](https://github.com/hochoacohai8a5-hue/Linux-for-redmi-note-12-4G-7.4-2026/tree/9a550b3ae28f404e3cb7fcfade10fd0c573345e8) khác 11 file khi so trực tiếp hai đầu nhánh, gồm mã khay SIM, BQ25890, SC8551, charge pump và DTS. Các file C của panel, DISPCC, GPUCC và DRM dùng ở đây giống nhau giữa hai nhánh. Wiki mô tả cùng board ID có thể đi kèm SC8551A hoặc LN8000. Chưa chọn charge pump theo board ID.
- [ACK gốc tại 2f3e382098ef](https://android.googlesource.com/kernel/common/+/2f3e382098ef130bec6414b2defdd53252d32848) có sẵn DRM/MSM, DSI, DSC, Adreno và hạ tầng clock Qualcomm. Các patch 0001–0006 từ [đợt trước](https://github.com/hochoacohai8a5-hue/Linux-for-redmi-note-12-4G-7.4/tree/2ceb8acd9a2f8a8aded2beecf018d0c900d4ada7/backports/android17-6.18) vẫn là nền để áp dụng phần mới.

## Những thay đổi có ảnh hưởng tới phần cứng

| Patch | Thành phần | Quyết định khi chuyển xuống 6.18 |
|---|---|---|
| [0007](patches/0007-sm6225-display-gpu-clocks.patch) | DISPCC, GPUCC | Dùng header ID đã có trong 0006. Thêm driver, Kconfig, Makefile và binding. GPUCC được link nhưng node vẫn tắt. |
| [0008](patches/0008-sm6225-dpu-dsi-adreno.patch) | DPU 6.10, MDSS và PLL | Dùng bảng VBIF dạng mảng của 6.18 với số phần tử rõ ràng. Làm tròn lên OPP MDP có hỗ trợ, giữ yêu cầu giải phóng rate bằng 0 và kiểm tra trần. Chỉ áp dụng cho DPU SM6225. |
| 0008 | DSI PHY 7 nm | Donor dùng bố cục SM6375. Gắn compatible SM6225 riêng cho cấu hình thử, lấy runtime PM khi khởi tạo PLL, giới hạn DIGTOP và xử lý divider ban đầu bằng 0 cho compatible này. Chưa đo thanh ghi trên máy. |
| 0008 | Adreno 610 | Bổ sung ánh xạ fuse 235 → 1 và 216 → 2 vào bảng A610 chung. Giữ các giá trị của Bengal. Phải đọc speed bin và kiểm tra OPP trên đúng máy trước khi bật GPU. |
| [0009](patches/0009-xiaomi-m7-panel.patch) | Panel M7 | Dùng chuỗi DCS của donor, 1080 × 2400, mode 120 Hz, RGB888, DSC 1.1 hai slice 540 × 20, backlight 11 bit. Khôi phục mode_flags sau đọc và ghi độ sáng kể cả khi DCS lỗi. |
| [0010](patches/0010-sm6225-display-lab.patch) | Hai DTB thử riêng | Tắt simple framebuffer trong cấu hình thử, bật DISPCC, MDSS, DSI và PHY. Giữ cả hai MMC, UFS, GPU, GPUCC và Adreno SMMU tắt. GPIO range bằng 114 gồm UFS_RESET theo pinctrl. |

Tên panel trong mã là `xiaomi,m7-38-0c-0a`. Nguồn I/O lấy từ PM6125 L9, nguồn DSI từ L18. Chân reset là TLMM 82, enable là PM6125 GPIO 9, TE dùng GPIO 81. Test đối chiếu hai chiều DPU ↔ DSI ↔ panel, thứ tự bốn lane, clock và sáu OPP MDP từ 19,2 tới 560 MHz. Việc khớp phandle chưa xác nhận điện áp hay trình tự cấp nguồn trên máy.

Cả hai DTB RAM giữ đúng SHA-256 của bản trước. Cấu hình thử kế thừa node RAM có độ dài 0. **Không flash, không nạp DTB này bằng fastboot boot.** Phải xác minh bản đồ RAM, reserved memory, framebuffer và FDT sau khi bootloader sửa. Đường nạp trên QEMU sử dụng [máy ảo virt](https://www.qemu.org/docs/master/system/arm/virt.html) với DT riêng.

## Phân loại cho lần thử kế tiếp

| Nhóm | Phạm vi | Điều kiện để đi tiếp |
|---|---|---|
| A | DRM/MSM, framework DSI, DSC, OPP, clk và UFS core có trong ACK | Đo probe, nguồn, IRQ và các liên kết thực tế trên máy. |
| B | TLMM, GCC, QMP UFS, DISPCC, GPUCC, M7, DPU, DSI và bảng speed bin được chuyển từ donor | Lấy log sớm qua đường RAM đã xác minh. Kiểm tra MDSS GDSC, PLL lock, truyền PPS, first frame và suspend/resume theo thứ tự. |
| C | Firmware Adreno, đường SMMU, modem, camera, TEE, KeyMint và HAL Android | Đối chiếu firmware và giao diện vendor của đúng biến thể. Chưa có bằng chứng chạy Android hoặc giải mã dữ liệu trong recovery. |
| D | Sai khác phần cứng chưa được nhận diện | Chưa có đủ bằng chứng để kết luận phải viết driver mới. Wiki và DTS ghi FT3519. Xác minh IC thực tế trước khi chọn cấu hình cảm ứng cho máy được báo là FT5452. |

## Tái hiện trên host

Từ thư mục chứa README, chuẩn bị checkout sạch như [hướng dẫn](README.md). Cần thêm Mako và lxml cho Python, fdtget, fdtput, libdw và zlib. Mỗi lần dùng một thư mục đích mới. Chọn `display-objects` để dừng sau bước biên dịch 19 object và bốn DTB, hoặc chạy toàn bộ như sau.

```bash
common="$HOME/ack618/common"
lab="$HOME/ack618/display"
JOBS=8 bash build-smoke.sh "$common" "$lab" display-image
python3 -B test_display.py "$lab/common" "$lab/out"
bash module-probe.sh "$lab/common" "$lab/out" "$lab/modules"
bash ram/build.sh "$lab/common" "$lab/out" "$lab/ram"
bash ram/qemu.sh "$lab/out/arch/arm64/boot/Image" "$lab/ram/initramfs.cpio.gz" "$lab/virt"
bash check-bindings.sh "$lab/common" "$lab/out" "$lab/validation"
```

Xem [cách thử thêm shim](ram/README.md). Các module được biên dịch riêng chỉ để đo phụ thuộc, trùng các driver built-in. Không cài chúng. Không tái sử dụng .ko 5.15.

## Phạm vi kiểm thử

- Worktree sạch áp 10 patch theo thứ tự, 55 blob ACK đã đối chiếu. Build `display-objects` qua 90 điều kiện Kconfig, 19 object ELF AArch64 và bốn DTB. Bản Image được link bằng Kbuild tăng dần trên cây đã có nền DWARF5. So khớp toàn bộ 44 file nguồn thay đổi và .config giữa hai cây.
- `test_display.py` chạy sáu test trên host. Trong đó có tám giao dịch đọc/ghi giả lập, gồm thành công và lỗi với LPM bật hoặc tắt. Các trường hợp DTB âm tính chỉ sửa bản sao tạm.
- `Image` dài 39.000.576 byte, không còn export có CRC bằng 0. Bảy module thử có 142 import phân biệt, trong đó 26 tên không xuất hiện nguyên văn trong hợp các danh sách đã quét. So CRC với vmlinux cục bộ chưa đánh giá được [KMI chính thức](https://source.android.com/docs/core/architecture/kernel/abi-monitor). Chưa chạy Kleaf hoặc ABI diff với bản phát hành.
- Sáu binding phần hiển thị và clock qua dt-doc-validate. Lệnh cuối trả mã 1. Còn 17 chẩn đoán mỗi DTB ở USB PHY, SDHCI, UFS, Adreno SMMU, IMEM, IPA, CCI và Venus. Bộ tạo schema cũng bỏ qua gunyah-cma-mem.yaml do lỗi parse. Không thấy chẩn đoán mới ở chuỗi hiển thị. checkpatch với bốn patch mới báo 0 lỗi và 10 cảnh báo về MAINTAINERS, tách binding và độ dài trợ giúp Kconfig.
