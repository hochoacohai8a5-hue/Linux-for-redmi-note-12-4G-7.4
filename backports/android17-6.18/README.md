# Bộ thử nghiệm tapas / topaz · ACK 6.18.39

Nhánh chứa bộ **patch cho ACK**, thư mục gốc repo vẫn là donor Linux 7.4. Chỉ áp dụng patch trên checkout kernel/common đúng commit. Không build thư mục gốc 7.4 để kiểm tra ACK.

**[Mốc mới nhất · Màn hình M7 và clock SM6225](DISPLAY.md)**. Đã áp 10 patch lên ACK 6.18.39, build 19 object AArch64 và kiểm tra bốn DTB. Image có driver mới vào PID 1 trên QEMU trực tiếp và qua shim. [Log đo](evidence/display-run.txt) ghi 90 điều kiện Kconfig, các bài test và bảy module thử. Chưa boot điện thoại, chưa xác nhận màn hình 120 Hz hay GPU. Còn [17 chẩn đoán schema trên mỗi DTB](evidence/display-dt.txt).

Hai DTB RAM chẩn đoán giữ nguyên SHA-256. Hai DTB `display-lab` chỉ để phân tích offline, không dùng để boot hoặc flash. Xem [kết quả sáu patch đầu](RESULTS.md), [thử QEMU](ram/README.md) và [đánh giá ban đầu](tapas-ack618-audit-vi.md) để đối chiếu với mốc cũ.

### Build thử trên Linux

Cần Git, Bash, Python 3.10+, GNU Make, Clang/LLVM và LLD, flex, bison, m4, bc, headers OpenSSL và libelf, cùng fdtget và fdtput từ device-tree-compiler. Bản display dùng thêm Python Mako, lxml, libdw-dev và zlib1g-dev. Dùng checkout sạch của kernel/common bên ngoài repo này. Thư mục đích mới, không có khoảng trắng. Chạy từ thư mục chứa README này.

```bash
mkdir -p "$HOME/ack618"
git init "$HOME/ack618/common"
git -C "$HOME/ack618/common" fetch --depth=1 https://android.googlesource.com/kernel/common 2f3e382098ef130bec6414b2defdd53252d32848
git -C "$HOME/ack618/common" checkout --detach FETCH_HEAD
JOBS=4 bash build-smoke.sh "$HOME/ack618/common" "$HOME/ack618/test1" objects
JOBS=4 bash build-smoke.sh "$HOME/ack618/common" "$HOME/ack618/test-image" dwarf-image
JOBS=4 bash build-smoke.sh "$HOME/ack618/common" "$HOME/ack618/test-display" display-image
```

Dùng `display-image` cho bản thử mới có DRM/MSM và DWARF5. Lệnh `display-objects` chỉ build các object và DTB của cấu hình này. Lệnh objects kiểm tra nhanh cấu hình RAM cũ. Lệnh dwarf-image tạo cả kernel, dùng DWARF5 và gendwarfksyms. Có thể chọn image để tái hiện bản nhẹ. Chọn thư mục đích mới mỗi lần. Với `dwarf-image` cần thêm libdw-dev và zlib1g-dev hoặc gói tương đương. Script tạo worktree detached ở `test1/common`, chỉ áp dụng patch ở đó, build vào `test1/out` và lưu kết quả ở `test1/objects.txt`. Bản DWARF5 tạo `test-image/out/arch/arm64/boot/Image` và `test-image/image.txt`. Giữ worktree để kiểm tra tiếp. Không tự gọi adb hoặc fastboot.

Đây là [Kbuild với LLVM](https://docs.kernel.org/kbuild/llvm.html) dùng `gki_defconfig` cộng [fragment](sm6225-bringup.config) trên Debian LLVM 19.1.7. Bản nhẹ tắt Rust, DWARF và BTF, giữ WERROR. Cấu hình `dwarf-image` bật lại DWARF5. Không dùng bản nhẹ cho vendor module vì có 4 export thiếu phiên bản. Một số driver Qualcomm được build thẳng vào kernel. [Toolchain ACK](https://android.googlesource.com/kernel/common/+/2f3e382098ef130bec6414b2defdd53252d32848/build.config.constants) chỉ định r596125 và Rust 1.91.1.p5. Còn cần Kleaf, kiểm tra KMI, module và thử máy. Hash object phụ thuộc đường dẫn build. Không nạp module 5.15 vào bản thử 6.18.

### Giới hạn DTB thử trong RAM

- Board ID lấy từ donor. Tapas dùng `0x20022 0`, topaz dùng `0x30022 0`, cùng MSM ID `518 0x10000`. Cần đối chiếu với từng máy. DTB chỉ khai báo USB 2.0 peripheral, không bật OTG. Cây rút gọn giữ PMIC, RPM, phím, framebuffer bàn giao và HS PHY. Tắt cả hai MMC, UFS host và UFS PHY, GPU và đường hiển thị DPU. Không đưa cấu hình sạc, camera, âm thanh, modem, NFC hay cảm ứng của board vào bài thử này.
- **Không boot trực tiếp hai DTB.** Dung lượng trong `/memory@80000000/reg` bằng 0 chờ bootloader hoặc shim điền. Phải xác minh bản đồ RAM, vùng dành riêng và framebuffer trên đúng biến thể. [Ghi chú bring-up tapas](https://github.com/Sype0/pmos-tapas) mô tả việc ABL cấp DT vendor và trường hợp RAM 6 GB. Không suy ra bản đồ RAM của máy khác từ đó. Cần kiểm tra cả vùng Image và BSS theo [giao thức arm64](https://docs.kernel.org/arch/arm64/booting.html).
- DTC biên dịch thành công chỉ xác nhận cây tạo được. Đã chạy dt-validate trên hai DTB. Còn 17 thông báo mỗi board. Chưa có kết quả probe hoặc boot SM6225. Khai báo simple-framebuffer không chứng minh panel sáng. USB peripheral chưa tạo ACM hoặc ADB. Tắt storage trong DT là một giới hạn của phép thử, chưa phải bảo đảm an toàn khi thay DT hoặc shim.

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

Công cụ so HEAD với `2f3e382098ef130bec6414b2defdd53252d32848`, đối chiếu Git blob ID của 55 file ACK và áp thử lần lượt 10 patch ở thư mục tạm. Mã 2 báo sai revision hoặc khác bộ file đã đối chiếu. Mã 0 chỉ cho biết đúng bộ file và qua phép kiểm tra patch. Thêm `--config /duong/dan/den/.config` để xem các lựa chọn quan trọng từ config đã resolve. `unset/unknown` không tự chứng minh driver không tồn tại. Không dùng gki_defconfig thay .config để kết luận.

### Khi cần tạo baseline vanilla

```bash
bash build-vanilla.sh "$HOME/tapas-ack618-clean"
```

Script cần thư mục đích mới, nguồn tải Google và dung lượng cho checkout cùng bản build. Phải có lệnh `repo` trên PATH. Script gắn SHA riêng cho kernel/common, giữ nhánh manifest chính thức cho toolchain và ghi `resolved-manifest.xml` để chốt các dependency sau khi sync. Máy 8 GB nên bắt đầu với số job thấp, script dùng hai job. Không chạy lệnh này bên trong cây 7.4 đang dùng. Script không áp dụng patch, không đóng gói boot cho điện thoại. Đã kiểm tra cú pháp Bash. Chưa xác minh sync hoặc build trong môi trường có đầy đủ Kleaf.

Xem [tài liệu build kernel AOSP](https://source.android.com/docs/setup/build/building-kernels). Giữ nguyên thẻ GKI vanilla để so sánh với nhánh riêng. Để xác minh một bản GKI phát hành cụ thể cần pin thêm manifest build tương ứng, toolchain và artifacts cùng build ID.

## Mười patch nguồn

Nguồn cho nhóm 0007–0010 là [sm6225-tapas 7.4-2026](https://github.com/hochoacohai8a5-hue/Linux-for-redmi-note-12-4G-7.4-2026/tree/34e6dce784580873bd55ab101d9e582812566c34). Nguồn cho nhóm 0001–0006 là [sm6225-tapas-integrated](https://github.com/hochoacohai8a5-hue/Linux-for-redmi-note-12-4G-7.4/tree/4f4db171a2005d7e3078343c7599fce8e6b9d740). Đích là [ACK 6.18.39](https://android.googlesource.com/kernel/common/+/2f3e382098ef130bec6414b2defdd53252d32848). Giữ nguyên giấy phép và thông tin bản quyền trong các file chuyển xuống. Đây là unified diff dùng với git apply, không dùng git am. Không có commit hoặc chữ ký tác giả giả lập.

| Patch | Phạm vi và giới hạn |
|---|---|
| 0001 | TLMM, binding, Makefile, Kconfig. Khai báo rõ `intr_target_reg = 0x8 + 0x1000 * id`. [7.4 dùng fallback](https://github.com/hochoacohai8a5-hue/Linux-for-redmi-note-12-4G-7.4/blob/4f4db171a2005d7e3078343c7599fce8e6b9d740/drivers/pinctrl/qcom/pinctrl-msm.c#L100-L116) còn [ACK đọc trực tiếp theo offset](https://github.com/aosp-mirror/kernel_common/blob/2f3e382098ef130bec6414b2defdd53252d32848/drivers/pinctrl/qcom/pinctrl-msm.c#L85-L102). Giữ danh sách GPIO reserved của donor, cần kiểm chính xác trên BOM. |
| 0002 | Delta PLL chung giữa merge base `6628e7d4c6b25c8d18f1345e3a20d21829aae7e4` và donor. Liên quan Trion/Lucid FSM và Zonda. Có ảnh hưởng ngoài SM6225, phải review độc lập và xác minh rate, lock, dynamic update và các consumer khác trước khi tích hợp. Chỉ dành cho nhánh thử, chưa đề nghị merge. |
| 0003 | GCC SM6225, header ID, binding và Kconfig. Kiểm tra parent, GDSC, PLL, reset, gate luôn bật và đối chiếu với stock. Cùng 0001 không tự bật theo ARCH_QCOM trong ACK. Cần cấu hình tường minh `CONFIG_SM_GCC_6225` và `CONFIG_PINCTRL_SM6225` với đủ dependency. |
| 0004 | Match `qcom,sm6225-qmp-ufs-phy` theo bảng `sm8150_ufsphy_cfg` trong donor và hai vị trí trong binding. Kiểm tra giới hạn gear và rail riêng. Không thay đường ICE, không chứng nhận crypto. |
| 0005 | Thêm FT3518, binding FT3519 với fallback FT3518 và kiểm tra slot. Giữ dữ liệu FT5452 riêng. Phải xác minh IC thật và scale tọa độ. Không thay firmware touch. |
| 0006 | Backport sm6225.dtsi, hai header ID clock và hai DTB chẩn đoán. Header cung cấp ID cho 0007. |
| 0007 | DISPCC và GPUCC. Giữ GPUCC tắt trong cả hai cấu hình DT. |
| 0008 | MDSS, DPU 6.10, DSI PHY 7 nm và speed bin Adreno 610. |
| 0009 | Panel M7 AMOLED, DSC, backlight và khôi phục chế độ DSI khi lỗi DCS. |
| 0010 | Hai DTB display-lab riêng. Giữ UFS, GPU và thẻ nhớ tắt. |

Kiểm tra trước trên checkout riêng chưa sửa.

```bash
KIT="$PWD"
COMMON="$HOME/tapas-ack618-clean/common"
python3 -B "$KIT/check_ack.py" "$COMMON"
```

Nên dùng build-smoke.sh vì các patch sau phụ thuộc vào patch trước. Khi áp dụng thủ công, dùng một worktree ACK thử nghiệm sạch ở đúng commit và đặt LAB trỏ đến đó.

```bash
for patch in "$KIT"/patches/*.patch; do
    git -C "$LAB" apply --index --whitespace=error-all "$patch" || exit 1
done
git -C "$LAB" diff --cached --check
```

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
- `evidence/donor-7.4.csv` ghi ở mốc đầu, có 147 đường dẫn của GitHub compare từ merge base. Không được dùng làm danh sách đầy đủ cho backport. Patch 0005 là ví dụ khác biệt đã có ở nền 7.4.
- `evidence/sources.tsv` ghi SHA của 47 blob ACK và 33 blob donor dùng cho phép đối chiếu. `evidence/patch-check.txt` ghi kiểm tra năm patch đầu trên tập file đích, parse YAML và đối chiếu tên các hằng GCC. `evidence/check-subset.txt` ghi lần thử với tập con không có Git HEAD, mã 2 theo thiết kế.
- `evidence/image-tests.txt` ghi test ảnh tổng hợp cho boot v3/v4, vendor v4 nhiều fragment, dữ liệu cắt ngắn, phân tách output và từ chối ghi đè. Chưa thử trên ROM Xiaomi thật hoặc LZ4 thực tế. Xem [kết quả schema](RESULTS.md) cho phạm vi đã kiểm tra. Chưa xác nhận KMI hoặc boot máy.

Lịch sử phiên bản nằm ở phần đầu báo cáo. Bản phát hành nghiên cứu ngày 23/12/2026.
