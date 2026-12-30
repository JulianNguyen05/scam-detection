# Nguồn cảnh báo cho đợt 2

Các bài dưới đây được AI (Claude) mở ngày 30/12/2026 và đọc phần nội dung chính trước khi soạn `vi-dot-2.txt`.
Hội thoại là do AI soạn, không trích từ nguồn. Nguồn chỉ cho thấy thủ đoạn có thật; nguồn không xác nhận nhãn từng lượt và không nói về các hội thoại bình thường.

- **khớp**: nguồn mô tả đúng thủ đoạn chính của tình huống.
- **gần**: chỉ khớp một phần, xem ghi chú.
- **chưa có**: chưa tìm bài đối chiếu; kịch bản do AI soạn.

## Tập test

| Tình huống | Mức khớp | Nguồn | Ghi chú |
|---|---|---|---|
| cong_an chay_an | khớp | [1] | Tự xưng điều tra viên, kiểm sát viên; gửi quyết định khởi tố giả; đòi tiền số. Dặn giấu luật sư là phần soạn thêm |
| ve_tour ve_may_bay | khớp | [2] | Đại lý giả, mã giữ chỗ giả, báo lỗi để đòi chuyển thêm |
| dau_tu san_vang | khớp | [3] [4] | Tập giao dịch bằng tiền của công ty rồi rủ nạp tiền thật; đòi thuế, phí mới cho rút |
| nha_dat phong_tro | khớp | [5] [6] | Lấy ảnh trên mạng, nói nhiều người hỏi, đòi cọc trước khi xem phòng |
| tinh_cam qua_nuoc_ngoai | khớp | [7] [8] | Tự xưng quân nhân ở nước ngoài gửi quà; người khác giả hải quan, sân bay đòi phí |
| tro_cap bao_hiem_y_te | khớp | [9] | Giả cán bộ y tế phường, gửi link cài ứng dụng bảo hiểm y tế, lấy OTP. Tin nhắn “trùng mã thẻ” là biến thể soạn thêm |
| viec_lam ngan_hang_online | khớp | [10] | Phỏng vấn, làm bài kiểm tra trực tuyến rồi đòi ký quỹ cho “dự án quỹ” |
| nguoi_than con_bi_giu | gần | [11] [6] | Người học bị ép xin tiền gia đình: khớp. Con bị giữ ở biên giới đòi tiền chuộc: chưa có nguồn |

## Tập val

| Tình huống | Mức khớp | Nguồn | Ghi chú |
|---|---|---|---|
| tu_thien benh_nhi | khớp | [12] [13] | Giả bệnh viện, bịa hoàn cảnh bệnh nhi, nhận tiền vào tài khoản cá nhân |
| trung_thuong ve_cao | khớp | [14] | Livestream cào vé, đòi thuế nhận thưởng, báo sai cú pháp để đòi chuyển lại |
| nha_dat lam_so_do | khớp | [15] | Khoe quen cơ quan nhà nước, nhận làm sổ đỏ trọn gói, giữ giấy tờ gốc |
| tinh_cam nho_lam_nhiem_vu | khớp | [8] [16] | Nhờ đăng nhập làm nhiệm vụ giúp rồi rủ nạp tiền |
| nguoi_than trai_he | khớp | [17] | Trại hè giả, đưa vào nhóm Telegram làm nhiệm vụ chuyển tiền |
| dien_nuoc cat_dien | khớp | [18] | Đòi trả tiền điện gấp, dọa cắt điện, gửi ứng dụng giả hoặc mã QR |
| dau_tu chung_khoan | khớp | [4] | Cho rút thử khoản nhỏ, sau đó đòi phí 10% và thuế 10% |

## Tập train

| Tình huống | Mức khớp | Nguồn | Ghi chú |
|---|---|---|---|
| cong_an con_vi_pham | gần | [1] | Nguồn là người nhà của bị can thật |
| cong_an phong_chay | chưa có |  |  |
| cong_an tam_tru | chưa có |  |  |
| nha_mang esim | chưa có |  |  |
| nha_mang so_dep | chưa có |  |  |
| ngan_hang lai_tiet_kiem | chưa có |  |  |
| ngan_hang the_chip | chưa có |  |  |
| ngan_hang dieu_tra_noi_bo | chưa có |  |  |
| shipper hang_tang | chưa có |  |  |
| shipper doi_ca_giao | chưa có |  |  |
| shipper don_la | chưa có |  |  |
| tro_cap nguoi_co_cong | chưa có |  |  |
| tro_cap ho_tro_bao_lu | chưa có |  |  |
| nguoi_than ban_cu_lam_an | chưa có |  |  |
| nguoi_than thay_co_giao | chưa có |  |  |
| viec_lam gia_cong_tai_nha | chưa có |  |  |
| viec_lam gia_su | gần | [6] | Nguồn nói chung về việc làm thêm đòi phí hồ sơ |
| vay bao_lanh | chưa có |  |  |
| vay cho_vay_nong | chưa có |  |  |
| chuyen_nham vi_dien_tu | chưa có |  |  |
| ve_tour tour_hanh_huong | chưa có |  |  |
| ve_tour thue_xe | chưa có |  |  |
| dau_tu tien_so | gần | [16] [3] | Làm quen từ nhóm bất động sản rồi rủ đầu tư |
| dau_tu gop_von_quan | chưa có |  |  |
| dau_tu uy_thac | chưa có |  |  |
| tinh_cam quen_muon_tien | gần | [8] | Nguồn nói về nhiệm vụ và quà, không nói mượn tiền |
| tinh_cam tong_tien | chưa có |  |  |
| trung_thuong tri_an_khach_hang | chưa có |  |  |
| trung_thuong quay_so_livestream | gần | [14] | Nguồn là vé cào, không phải vàng hay đá quý |
| tu_thien sua_chua | gần | [13] | Nguồn không nói về chùa |
| nha_dat nha_o_xa_hoi | chưa có |  |  |
| nha_dat coc_dat | gần | [15] | Nguồn nói về dịch vụ giấy tờ đất |
| mang_xa_hoi ban_quyen_trang | chưa có |  |  |
| mang_xa_hoi tich_xanh | khớp | [19] |  |
| mang_xa_hoi binh_chon | chưa có |  |  |

## Danh sách nguồn

1. Báo Công an TP.HCM (Công an TP.HCM), 13/11/2024. [Thủ đoạn mạo danh Công an, VKS liên hệ người nhà bị can, bị cáo lừa “chạy án”](https://congan.com.vn/vu-an/canh-giac/thu-doan-mao-danh-co-quan-dieu-tra-vks-lien-he-nguoi-nha-bi-can-bi-cao-lua-chay-an_169974.html)
2. Báo Công an TP.HCM (Công an TP.HCM), 19/04/2025. [Cảnh báo thủ đoạn lừa đảo mua vé máy bay giá rẻ dịp nghỉ lễ 30/4](https://congan.com.vn/vu-an/phong-chong-toi-pham-tren-khong-gian-mang/canh-bao-thu-doan-lua-dao-mua-ve-may-bay-gia-re-dip-nghi-le-304_176884.html)
3. Báo Công an TP.HCM, 17/07/2025. [Mất 5 tỷ đồng vì đầu tư... sàn vàng ảo](https://congan.com.vn/vu-an/phong-chong-toi-pham-tren-khong-gian-mang/mat-5-ty-dong-vi-dau-tu-san-vang-ao_180516.html)
4. Báo Công an TP.HCM, 06/12/2023. [“Bay” hàng trăm triệu đồng vì đầu tư chứng khoán “ảo”](https://congan.com.vn/vu-an/canh-giac/bay-hang-tram-trieu-dong-vi-dau-tu-chung-khoan-ao_156181.html)
5. Cổng TTĐT Bộ Công an (Công an Bắc Ninh), 26/06/2026. [Khởi tố 02 đối tượng lừa đảo đặt cọc thuê nhà trọ đẹp, giá rẻ qua mạng](https://bocongan.gov.vn/bai-viet/canh-giac-voi-chieu-tro-lua-dao-dat-coc-thue-nha-tro-qua-mang-1782485063)
6. Cổng TTĐT Bộ Công an (Công an Hải Phòng), 25/08/2026. [Cảnh báo các thủ đoạn lừa đảo học sinh, tân sinh viên mùa tựu trường](https://bocongan.gov.vn/bai-viet/catp-hai-phong-canh-bao-cac-thu-doan-lua-dao-bua-vay-hoc-sinh-tan-sinh-vien-mua-tuu-truong-1787629964)
7. Báo Công an nhân dân (Bộ Công an), 02/02/2023. [Tái diễn trò lừa bịp “sỹ quan vùng chiến sự cần gửi quà cho em”](https://cand.vn/tai-dien-tro-lua-bip-sy-quan-vung-chien-su-can-gui-qua-cho-em-post682310.html)
8. Báo Công an TP.HCM, 18/07/2024. [Cảnh giác những chiếc bẫy lừa tình qua mạng](https://congan.com.vn/vu-an/canh-giac/canh-giac-nhung-chiec-bay-lua-tinh-qua-mang_164856.html)
9. Cổng TTĐT Bộ Công an (Công an Sơn La), 23/05/2026. [Ngăn chặn đối tượng lừa đảo 180 triệu đồng của người dân trên không gian mạng](https://bocongan.gov.vn/bai-viet/cong-an-phuong-kip-thoi-ngan-chan-doi-tuong-lua-dao-180-trieu-dong-cua-nguoi-dan-tren-khong-gian-mang-1779532383)
10. Báo Công an TP.HCM (Công an Hà Nội), 19/10/2025. [Thủ đoạn mạo danh ngân hàng tuyển dụng nhân viên online rồi chiếm đoạt tài sản](https://congan.com.vn/vu-an/canh-giac/thu-doan-mao-danh-ngan-hang-tuyen-dung-nhan-vien-online-roi-chiem-doat-tai-san_184552.html)
11. Cổng TTĐT Bộ Công an (Công an TP Huế), 09/09/2025. [Cảnh báo thủ đoạn lừa đảo bằng hình thức “bắt cóc online”](https://bocongan.gov.vn/bai-viet/cong-an-thanh-pho-hue-canh-bao-thu-doan-lua-dao-bang-hinh-thuc-bat-coc-online-1757467337)
12. Báo Công an nhân dân, 29/04/2025. [Giả mạo fanpage bệnh viện để kêu gọi từ thiện](https://cand.vn/gia-mao-fanpage-benh-vien-de-keu-goi-tu-thien-post766807.html)
13. Báo Công an TP.HCM (Công an Đà Nẵng, Quảng Ngãi), 28/07/2025. [Bịa chuyện thương tâm kêu gọi từ thiện để trục lợi](https://congan.com.vn/vu-an/phong-chong-toi-pham-tren-khong-gian-mang/bia-chuyen-thuong-tam-keu-goi-tu-thien-de-truc-loi_181005.html)
14. Báo Công an nhân dân (Công an Tây Ninh), 06/10/2025. [Cảnh báo mạo danh chương trình “xổ số cào trúng thưởng” để lừa đảo](https://cand.vn/canh-bao-mao-danh-chuong-trinh-xo-so-cao-trung-thuong-de-lua-dao-post783665.html)
15. Báo Công an nhân dân (Công an Thừa Thiên Huế), 08/01/2025. [Cảnh báo thủ đoạn lừa đảo chiếm đoạt tài sản liên quan đến đất đai](https://cand.vn/canh-bao-thu-doan-lua-dao-chiem-doat-tai-san-lien-quan-den-dat-dai-post755842.html)
16. Báo Công an TP.HCM (Bộ Công an), 05/05/2025. [Bộ Công an cảnh báo về nhiều phương thức lừa đảo, dụ dỗ đầu tư](https://congan.com.vn/vu-an/phong-chong-toi-pham-tren-khong-gian-mang/bo-cong-an-canh-bao-ve-nhieu-phuong-thuc-lua-dao-du-do-dau-tu_177613.html)
17. Báo Công an nhân dân (Cục An toàn thông tin), 08/04/2024. [Cảnh giác thủ đoạn mạo danh trại hè Công an để lừa đảo](https://cand.vn/canh-giac-thu-doan-mao-danh-trai-he-cong-an-de-lua-dao-post727616.html)
18. Báo Công an TP.HCM (Điện lực miền Nam), 17/03/2025. [5 thủ đoạn mạo danh ngành điện lực để lừa đảo, người dân cần cảnh giác](https://congan.com.vn/vu-an/canh-giac/5-thu-doan-mao-danh-nganh-dien-luc-de-lua-dao-nguoi-dan-can-canh-giac_175278.html)
19. Báo Công an nhân dân, 24/10/2024. [Xanh mặt vì “tích xanh”](https://cand.vn/xanh-mat-vi-tich-xanh-post748000.html)
