# Nguồn cảnh báo cho đợt 1

Các bài dưới đây được AI (Claude) mở và đọc ngày 30/12/2026 để đối chiếu với kịch bản lừa đảo trong `vi-dot-1.txt`.
Bài của tập val và test được đọc nội dung chính; bài chỉ dùng cho tập train mới đọc phần đầu.
Hội thoại là do AI soạn, không trích từ nguồn. Nguồn chỉ cho thấy thủ đoạn có thật; nguồn không xác nhận nhãn từng lượt và không nói về các hội thoại bình thường.

- **khớp**: nguồn mô tả đúng thủ đoạn chính của tình huống.
- **gần**: chỉ khớp một phần, xem ghi chú.
- **chưa có**: chưa tìm được bài phù hợp.

## Tập test

| Tình huống | Mức khớp | Nguồn | Ghi chú |
|---|---|---|---|
| cong_an to_giac | khớp | [1] [2] | Giả công an gọi video, bắt giữ kín và thuê nhà nghỉ; hứa lấy lại tiền đã mất rồi thu phí |
| nha_mang no_cuoc | khớp | [3] [4] | Đòi nợ cước giả; giả nhân viên viễn thông báo căn cước bị lợi dụng rồi chuyển sang công an |
| ngan_hang mo_the | khớp | [5] | Thuê hoặc dụ mở tài khoản, lấy mật khẩu và OTP |
| shipper hoan_hang | gần | [6] [7] | Hoàn tiền đơn hàng qua mã QR, link: khớp. Tin nhắn đòi phí hoàn, dọa đăng hình: chưa có nguồn |
| nguoi_than sep_nho | khớp | [7] [8] | Giả lãnh đạo bận họp nhờ chuyển tiền cho đối tác; khách đặt tiệc nhờ ứng tiền mua rượu. Nguồn thứ hai là giả khách doanh nghiệp, không phải cán bộ sở |
| viec_lam nguoi_mau_nhi | gần | [9] | Vào nhóm, mua hàng làm “thử thách”: khớp. Đòi phí hồ sơ ảnh: chưa có nguồn |
| chuyen_nham shop_hoan_tien | gần | [10] [11] | Quét mã QR để “lấy lại tiền” là lệnh chuyển đi: khớp. Người mua gửi bill giả: nguồn là để lấy hàng, không phải đòi hoàn tiền |
| ve_tour ve_ca_nhac | gần | [12] | Bán vé, đòi chuyển trước 100%: khớp. Link “xác nhận chỗ ngồi” giả: chưa có nguồn |

## Tập val

| Tình huống | Mức khớp | Nguồn | Ghi chú |
|---|---|---|---|
| cong_an giay_to_roi | gần | [13] | Giả công an báo có người nhặt được căn cước, đòi thông tin thẻ: khớp. Người lạ nhặt giấy tờ đòi phí gửi: chưa có nguồn |
| nha_mang doi_diem | gần | [14] | Giả nhân viên nhà mạng tặng quà, phiếu mua hàng. Nguồn mời đến nhận trực tiếp, không đòi OTP hay đổi điểm qua link |
| ngan_hang khoa_tai_khoan | khớp | [15] [16] | Đòi chuyển sang “tài khoản an toàn”, bắt giữ bí mật (nguồn: giả công an); link ngân hàng giả qua SMS |
| tro_cap hoan_thue | khớp | [17] [18] | Giả cán bộ thuế báo hoàn thuế, dụ mở link, cài ứng dụng. Tin nhắn phạt hộ kinh doanh chỉ gần với nguồn |
| vay giai_ngan_treo | khớp | [19] [20] | Báo sai thông tin tài khoản, dọa vẫn mang nợ, đòi thêm phí mới giải ngân |
| chuyen_nham coc_thua | gần | [21] [10] | Giả khách thuê gửi link nhận tiền quốc tế, đòi số thẻ và OTP: khớp. Cọc dư rồi đòi trả phần dư: chỉ gần |
| ve_tour combo_du_lich | khớp | [22] [23] | Tặng voucher, mời nghe giới thiệu, ép trả tiền trong ngày; combo giả đòi thanh toán trước 100% |

## Tập train

| Tình huống | Mức khớp | Nguồn | Ghi chú |
|---|---|---|---|
| cong_an cap_nhat_vneid | khớp | [24] |  |
| cong_an phat_nguoi | khớp | [25] |  |
| cong_an lien_quan_vu_an | khớp | [15] [1] |  |
| nha_mang chuan_hoa_sim | khớp | [26] |  |
| nha_mang nang_cap_5g | khớp | [27] |  |
| nha_mang su_co_internet | chưa có |  |  |
| ngan_hang giao_dich_la | chưa có |  |  |
| ngan_hang sinh_trac_hoc | khớp | [28] |  |
| ngan_hang nang_han_muc | khớp | [29] |  |
| shipper thu_ho_cod | khớp | [30] |  |
| shipper sai_dia_chi | chưa có |  |  |
| shipper boi_thuong_mat_hang | gần | [6] | Nguồn nói thu hồi hàng lỗi, bồi thường |
| shipper hang_hai_quan | gần | [31] | Nguồn là quà tặng từ người quen qua mạng |
| tro_cap qua_tet | khớp | [32] |  |
| tro_cap bao_hiem_xa_hoi | gần | [3] | Nguồn chỉ nêu tên cơ quan bị mạo danh |
| tro_cap hoc_bong | khớp | [33] [1] |  |
| tro_cap hoan_tien_dien | khớp | [34] |  |
| nguoi_than tai_nan | khớp | [35] |  |
| nguoi_than muon_tien | khớp | [7] [3] |  |
| nguoi_than hoc_phi | chưa có |  |  |
| nguoi_than doi_so | gần | [3] | Nguồn nói giả người thân bằng AI |
| viec_lam cong_tac_vien_online | khớp | [36] [3] |  |
| viec_lam lao_dong_nuoc_ngoai | gần | [3] | Nguồn chỉ nói chung về “việc nhẹ lương cao” |
| viec_lam phi_dao_tao | chưa có |  |  |
| viec_lam kho_hang | chưa có |  |  |
| vay vay_nhanh | khớp | [20] [19] |  |
| vay xoa_no_xau | khớp | [37] |  |
| vay dao_han | chưa có |  |  |
| vay the_tra_gop | chưa có |  |  |
| chuyen_nham chuyen_du | khớp | [10] [16] |  |
| chuyen_nham nham_so_tai_khoan | khớp | [10] |  |
| chuyen_nham bi_vay_ep | chưa có |  |  |
| ve_tour ve_xe_tet | chưa có |  |  |
| ve_tour khach_san | khớp | [38] [23] |  |
| ve_tour visa | chưa có |  |  |

## Danh sách nguồn

1. Cổng TTĐT Bộ Công an (Công an TP Huế), 09/09/2025. [Cảnh báo thủ đoạn lừa đảo bằng hình thức “bắt cóc online”](https://bocongan.gov.vn/bai-viet/cong-an-thanh-pho-hue-canh-bao-thu-doan-lua-dao-bang-hinh-thuc-bat-coc-online-1757467337)
2. Cổng TTĐT Bộ Công an (Công an Lâm Đồng), 24/09/2025. [Cảnh giác với thủ đoạn hỗ trợ lấy lại tiền bị lừa đảo](https://bocongan.gov.vn/bai-viet/canh-giac-voi-thu-doan-ho-tro-lay-lai-tien-bi-lua-dao-1758700973)
3. Cổng TTĐT Bộ Công an (Công an Hà Nội), 08/09/2026. [Nâng cao cảnh giác trước 25 kịch bản lừa đảo trên không gian mạng năm 2026](https://bocongan.gov.vn/bai-viet/nang-cao-canh-giac-truoc-25-kich-ban-lua-dao-tren-khong-gian-mang-nam-2026-1788865614)
4. Báo Công an TP.HCM (Công an Nghệ An), 26/12/2025. [Kịp thời ngăn chặn vụ giả danh nhân viên viễn thông gọi điện lừa đảo](https://congan.com.vn/vu-an/phong-chong-toi-pham-tren-khong-gian-mang/kip-thoi-ngan-chan-mot-vu-gia-danh-nhan-vien-vien-thong-goi-dien-lua-dao_187360.html)
5. Cổng TTĐT Bộ Công an (Công an Hải Phòng), 10/03/2026. [Cảnh báo thủ đoạn lôi kéo học sinh, sinh viên mở tài khoản ngân hàng tiếp tay cho tội phạm](https://bocongan.gov.vn/bai-viet/hai-phong-canh-bao-thu-doan-loi-keo-hoc-sinh-sinh-vien-mo-tai-khoan-ngan-hang-tiep-tay-cho-toi-pham-1773113453)
6. Cổng TTĐT Bộ Công an (Công an Hải Phòng), 28/09/2026. [Cảnh báo thủ đoạn lừa đảo mới khi mua hàng online](https://bocongan.gov.vn/bai-viet/xuat-hien-thu-doan-lua-dao-moi-khi-mua-hang-online-1790562304)
7. Báo Công an TP.HCM (Công an Lâm Đồng), 19/05/2026. [Cảnh báo thủ đoạn giả mạo tài khoản zalo của lãnh đạo để lừa đảo chiếm đoạt tài sản](https://congan.com.vn/vu-an/phong-chong-toi-pham-tren-khong-gian-mang/canh-bao-thu-doan-gia-mao-tai-khoan-zalo-cua-lanh-dao-de-lua-dao-chiem-doat-tai-san_192965.html)
8. Báo Công an TP.HCM (Công an Đồng Nai), 19/04/2023. [Cảnh giác với phương thức lừa đảo mới, tinh vi “đặt tiệc nhà hàng”](https://congan.com.vn/vu-an/canh-giac/dat-tiec-nha-hang-phuong-thuc-lua-dao-moi-tinh-vi_146117.html)
9. Báo Công an TP.HCM (Công an Tây Ninh), 27/08/2026. [Đằng sau bẫy “tuyển người mẫu nhí”](https://congan.com.vn/vu-an/canh-giac/dang-sau-bay-tuyen-nguoi-mau-nhi_196990.html)
10. Cổng TTĐT Bộ Công an (Công an Phú Thọ), 06/02/2026. [Cảnh giác thủ đoạn lừa đảo và quy trình xử lý an toàn khi chuyển nhầm tiền qua tài khoản](https://bocongan.gov.vn/bai-viet/canh-giac-thu-doan-lua-dao-va-quy-trinh-xu-ly-an-toan-khi-chuyen-nham-tien-qua-tai-khoan-1770361075)
11. Cổng TTĐT Bộ Công an (Công an Đồng Tháp), 27/06/2026. [Bắt giữ đối tượng dùng ứng dụng tạo thông báo chuyển tiền giả để lừa đảo](https://bocongan.gov.vn/bai-viet/bat-giu-doi-tuong-dung-ung-dung-tao-thong-bao-chuyen-tien-gia-de-lua-dao-1782557538)
12. Cổng TTĐT Bộ Công an (Công an Tây Ninh), 06/10/2026. [Vạch trần thủ đoạn lừa đảo bán vé Concert qua Threads](https://bocongan.gov.vn/bai-viet/lot-mat-na-dai-ly-ban-ve-concert-ao-tren-threads-lua-dao-hang-ty-dong-cua-hon-200-nan-nhan-1791275364)
13. Cổng TTĐT Bộ Công an (Công an Tuyên Quang), 16/06/2026. [Liên tiếp ngăn chặn kịp thời các vụ lừa đảo trên không gian mạng](https://bocongan.gov.vn/bai-viet/tuyen-quang-cong-an-co-so-ngan-chan-kip-thoi-vu-lua-dao-coc-tien-van-chuyen-tren-khong-gian-mang-1781601516)
14. Báo An ninh thế giới, 05/01/2026. [“Quà đắng” dịp cuối năm](https://antg.cand.com.vn/Phong-su/qua-dang-dip-cuoi-nam-i793193)
15. Cổng TTĐT Bộ Công an (Công an Cao Bằng), 20/07/2026. [Công an tỉnh Cao Bằng kịp thời ngăn chặn vụ lừa đảo giả danh Công an](https://bocongan.gov.vn/bai-viet/kip-thoi-ngan-chan-vu-gia-danh-cong-an-lua-120-trieu-dong-1784555894)
16. Báo Công an TP.HCM, 20/01/2022. [Cảnh giác thủ đoạn giả mạo ngân hàng để lừa đảo](https://congan.com.vn/vu-an/canh-giac/thu-doan-gia-mao-ngan-hang-de-lua-dao_126153.html)
17. Báo Công an TP.HCM, 05/03/2024. [Suýt sập bẫy lừa hoàn thuế](https://congan.com.vn/vu-an/canh-giac/suyt-sap-bay-lua-hoan-thue_159600.html)
18. Cổng TTĐT Bộ Công an (Công an Hà Nội), 26/07/2026. [Cảnh báo thủ đoạn giả mạo cán bộ nhà nước hỗ trợ đăng ký doanh nghiệp, thuế điện tử](https://bocongan.gov.vn/bai-viet/canh-bao-thu-doan-gia-mao-can-bo-nha-nuoc-ho-tro-dang-ky-doanh-nghiep-thue-dien-tu-1785067436)
19. Báo Công an TP.HCM, 16/12/2022. [Từ lừa đảo đến bị “khủng bố” khi vay tiền online](https://congan.com.vn/vu-an/canh-giac/chieu-cu-nhung-van-con-nhieu-nguoi-sap-bay_141249.html)
20. Cổng TTĐT Bộ Công an (Công an Bắc Ninh), 18/10/2026. [Bắc Ninh: Cảnh giác thủ đoạn giả danh nhân viên ngân hàng lừa đảo vay vốn](https://bocongan.gov.vn/bai-viet/bac-ninh-canh-giac-thu-doan-gia-danh-nhan-vien-ngan-hang-lua-dao-vay-von-1792286442)
21. Báo Công an TP.HCM, 09/03/2021. [Nữ chủ nhà mất 1,2 tỷ đồng vì nhấp vào đường link do khách thuê gửi](https://congan.com.vn/vu-an/canh-giac/nu-chu-nha-mat-12-ty-dong-vi-nhap-vao-duong-link-do-khach-thue-gui_108535.html)
22. Cổng TTĐT Bộ Công an (Công an Hải Phòng), 17/06/2026. [Cảnh báo về chiêu trò lừa đảo dưới hình thức “Hợp đồng kỳ nghỉ”](https://bocongan.gov.vn/bai-viet/catp-hai-phong-canh-bao-ve-chieu-tro-lua-dao-duoi-hinh-thuc-hop-dong-ky-nghi-1781660213)
23. Cổng TTĐT Bộ Công an, 09/04/2026. [Cảnh báo thủ đoạn lừa đảo mùa du lịch](https://bocongan.gov.vn/bai-viet/canh-bao-thu-doan-lua-dao-mua-du-lich-1775739673)
24. Báo Công an TP.HCM (Công an Đồng Nai), 27/11/2026. [Giả danh Công an chiếm đoạt 350 triệu đồng](https://congan.com.vn/vu-an/phong-chong-toi-pham-tren-khong-gian-mang/gia-danh-cong-an-chiem-doat-350-trieu-dong_200476.html)
25. Báo Công an TP.HCM, 10/09/2026. [Cảnh giác thủ đoạn mạo danh cơ quan Công an, gửi tin nhắn “phạt nguội” kèm đường link giả](https://congan.com.vn/vu-an/phong-chong-toi-pham-tren-khong-gian-mang/canh-giac-thu-doan-mao-danh-co-quan-cong-an-gui-tin-nhan-phat-nguoi-kem-duong-link-gia-de-lua-dao_197560.html)
26. Báo Công an TP.HCM, 03/08/2023. [Bài 3: Lừa đảo “khóa SIM” vì chưa chuẩn hóa thuê bao](https://congan.com.vn/vu-an/canh-giac/bai-3-lua-dao-khoa-sim-vi-chua-chuan-hoa-thue-bao_150685.html)
27. Báo Công an TP.HCM (Công an Thừa Thiên Huế), 21/03/2022. [Cảnh giác với chiêu lừa giả nhân viên viễn thông nâng cấp sim 3G, 4G](https://congan.com.vn/vu-an/canh-giac/canh-giac-voi-chieu-lua-gia-nhan-vien-vien-thong_128614.html)
28. Báo Công an TP.HCM (dẫn SHB), 10/07/2024. [SHB cảnh báo thủ đoạn lừa đảo mới: “Giả mạo hỗ trợ” đăng ký xác thực sinh trắc học](https://congan.com.vn/thi-truong/ngan-hang/shb-canh-bao-thu-doan-lua-dao-moi-gia-mao-ho-tro-dang-ky-xac-thuc-sinh-trac-hoc_164549.html)
29. Báo Công an TP.HCM, 04/12/2023. [Lừa tư vấn tăng hạn mức tín dụng để chiếm đoạt tài sản](https://congan.com.vn/vu-an/lua-tu-van-tang-han-muc-tin-dung-de-chiem-doat-tai-san_156093.html)
30. Báo Công an TP.HCM (Công an Đồng Nai), 08/09/2024. [Cảnh giác với chiêu trò giả danh shipper chiếm đoạt tài sản người mua hàng](https://congan.com.vn/vu-an/canh-giac/gia-danh-shipper-chiem-doat-tai-san-nguoi-mua-hang_166969.html)
31. Báo Công an nhân dân (Công an Đồng Nai), 23/07/2025. [Kịp thời ngăn chặn vụ lừa đảo “chuyển tiền phí để nhận quà của Việt kiều Mỹ”](https://cand.com.vn/Cong-nghe/kip-thoi-ngan-chan-vu-lua-dao-chuyen-tien-phi-de-nhan-qua-cua-viet-kieu-my-i775769)
32. Báo Công an TP.HCM (Công an TP.HCM), 01/09/2025. [Cảnh báo việc lợi dụng chính sách tặng quà cho người dân dịp Tết độc lập để lừa đảo](https://congan.com.vn/vu-an/phong-chong-toi-pham-tren-khong-gian-mang/canh-bao-viec-loi-dung-chinh-sach-tang-qua-cho-nguoi-dan-dip-tet-doc-lap-de-lua-dao_182621.html)
33. Báo Công an nhân dân, 07/07/2025. [Bẫy lừa từ bánh vẽ du học](https://cand.com.vn/Ho-so-Interpol/bay-lua-tu-banh-ve-du-hoc-i773912/)
34. Báo Công an nhân dân, 29/07/2023. [Cảnh báo thủ đoạn lừa đảo “hoàn trả tiền điện”](https://cand.com.vn/Lan-theo-dau-vet-toi-pham/canh-bao-thu-doan-lua-dao-hoan-tra-tien-dien-i702031/)
35. Báo Công an TP.HCM, 06/08/2023. [Bài 5: Giả danh giáo viên, nhân viên y tế báo người thân đang cấp cứu để lừa đảo](https://congan.com.vn/vu-an/canh-giac/bai-5-gia-danh-giao-vien-nhan-vien-y-te-bao-nguoi-than-dang-cap-cuu-de-lua-dao_150808.html)
36. Báo Công an TP.HCM (Công an Tuyên Quang), 30/12/2026. [Cảnh báo thủ đoạn lừa đảo tuyển cộng tác viên “kiếm tiền online” nhắm vào học sinh](https://congan.com.vn/vu-an/phong-chong-toi-pham-tren-khong-gian-mang/canh-bao-thu-doan-lua-dao-tuyen-cong-tac-vien-kiem-tien-online-tren-mang-xa-hoi-nham-vao-hoc-sinh_201781.html)
37. Báo Công an TP.HCM (Công an TP.HCM), 13/09/2025. [Công an TPHCM khuyến cáo các thủ đoạn lừa đảo sau vụ lộ dữ liệu cá nhân tại CIC](https://congan.com.vn/vu-an/phong-chong-toi-pham-tren-khong-gian-mang/cong-an-tphcm-khuyen-cao-cac-thu-doan-lua-dao-sau-vu-lo-du-lieu-ca-nhan-tai-cic_183093.html)
38. Báo Công an TP.HCM, 17/06/2025. [Lừa đảo đặt phòng khách sạn, homestay du lịch nghỉ dưỡng](https://congan.com.vn/vu-an/canh-giac/lua-dao-dat-phong-khach-san-homestay-du-lich-nghi-duong_179341.html)
