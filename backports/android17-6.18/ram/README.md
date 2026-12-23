# Thử PID 1 và đường chuyển quyền điều khiển trên QEMU

Mục tiêu là xác minh kernel arm64 khởi động được tới userspace tối giản. Cả hai bài thử đều dùng [QEMU virt](https://www.qemu.org/docs/master/system/arm/virt.html), 2 CPU ảo, 2 GiB RAM, TCG, không gắn ổ đĩa và không mở mạng. Kết quả này không kiểm tra ABL, RAM, PMIC, UFS, USB, framebuffer hay TEE của SM6225.

## Chạy lại

Dùng Linux với qemu-system-aarch64, Clang/LLD, gzip, GNU coreutils, Python 3 và device-tree-compiler. Bắt đầu trong thư mục chứa `build-smoke.sh` sau khi build `image` hoặc `dwarf-image`. Đổi đường dẫn `LAB` theo thư mục đã tạo.

```bash
LAB="$HOME/ack618/test-image"
bash ram/build.sh "$LAB/common" "$LAB/out" "$LAB/ram"
bash ram/qemu.sh "$LAB/out/arch/arm64/boot/Image" "$LAB/ram/initramfs.cpio.gz" "$LAB/direct"
```

`ram/build.sh` dùng nolibc, UAPI headers và gen_init_cpio từ chính ACK đã build. Initramfs chỉ chứa `/init`, `/sys`, `/dev/console` và `/dev/null` cùng thư mục cha. PID 1 đọc DT compatible và danh sách UDC trong sysfs chỉ đọc. Không có shell, ADB, USB gadget, mount block, xử lý PIN hay dịch vụ Android. `UDC count=0` là kết quả ghi nhận trong máy ảo. Tiến trình chỉ gọi poweroff khi nhận đối số thử nghiệm và đọc đúng `linux,dummy-virt`.

## Thử thêm shim

Dùng [mã nguồn Sype0/pmos-tapas](https://github.com/Sype0/pmos-tapas/tree/c5b6ab106f8277908a56b77a6a595d4ad0531dba) và kiểm tra nội dung trước khi chạy. Script kiểm SHA-256 của `shim/start.S` và `scripts/pack-shim.py`. Chỉ cần hai file này ở đúng đường dẫn. Không chạy script từ nhánh di động.

```bash
git init "$LAB/pmos"
git -C "$LAB/pmos" fetch --depth=1 https://github.com/Sype0/pmos-tapas.git c5b6ab106f8277908a56b77a6a595d4ad0531dba
git -C "$LAB/pmos" checkout --detach FETCH_HEAD
bash ram/qemu.sh "$LAB/out/arch/arm64/boot/Image" "$LAB/ram/initramfs.cpio.gz" "$LAB/both" "$LAB/pmos"
```

Bài thứ hai chạy đúng mã shim đã ghim. QEMU xuất DTB của máy ảo. Script gắn bootargs và vị trí cpio vào DTB này, rồi đóng DTB cùng kernel vào payload của shim. Cpio được QEMU đặt riêng tại `0x90000000` trong RAM ảo. Đó là địa chỉ của **bài thử QEMU**. Không dùng địa chỉ này trên điện thoại. Firmware v4 và vendor ramdisk Xiaomi vắng mặt trong cả hai bài. Shim dùng DTB kèm theo, bỏ FDT gốc trong x0. Không đưa `virt-only.bin` lên thiết bị. [Log của lần chạy đầu](../evidence/qemu.txt) ghi hai lần vào PID 1.

## Kiểm tra vùng nhớ trên host

`check_handoff.py` cần pylibfdt có `fdt_check_full`, đã thử với 1.7.2.post2. Test cần thêm dtc. Chạy từ thư mục cha.

```bash
python3 -B ram/test_handoff.py -v
python3 -B ram/check_handoff.py --help
```

Đầu vào thực gồm Image chưa nén, một DTB chẩn đoán, FDT cuối cùng sau khi ABL sửa trên chính máy và `--load` là địa chỉ shim đo được. Dùng file tin cậy, lưu cục bộ. DTB gốc trong vendor_boot có thể chưa chứa RAM thực. Không đưa FDT của máy lên repo vì có thể chứa định danh hoặc dữ liệu riêng.

Công cụ kiểm tra cặp ID, toàn vẹn FDT, vùng chứa shim và kernel, không gian Image kể cả BSS, bank RAM, vùng dành riêng tĩnh trong cả hai cây và memreserve. Chỉ kiểm đường chuyển tới `0x80000000`. Từ chối tự chuyển tới vị trí dự phòng. Các fixture trong [chín test](../evidence/handoff-tests.txt) đều tổng hợp. Không có kết quả nào chứng minh địa chỉ trên máy thật.

Bài kiểm tra không chép RAM vào cây đích, không chuyển vùng dành riêng, không xử lý phần cấp phát động, vị trí DTB và ramdisk do ABL cấp thêm, hay xác minh framebuffer, điều áp, firmware và AVB. DTB do bộ patch tạo **vẫn có dung lượng RAM bằng 0**. Thiếu một bước handoff đúng cho bản RAM cụ thể. Chưa có boot.img cho máy.
