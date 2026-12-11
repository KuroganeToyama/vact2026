from choropleth import HERE, load_data, make_index, make_map

# (column, tab name, title, label), in tab order
MAPS = [
    ("register_sess_01", "Đăng ký đợt 1",
     "SỐ THÍ SINH ĐĂNG KÝ V-ACT 2026 ĐỢT 1 TẠI CÁC ĐIỂM THI", "Số thí sinh đăng ký"),
    ("participate_sess_01", "Dự thi đợt 1",
     "SỐ THÍ SINH DỰ THI V-ACT 2026 ĐỢT 1 TẠI CÁC ĐIỂM THI", "Số thí sinh dự thi"),
    ("register_sess_02", "Đăng ký đợt 2",
     "SỐ THÍ SINH ĐĂNG KÝ V-ACT 2026 ĐỢT 2 TẠI CÁC ĐIỂM THI", "Số thí sinh đăng ký"),
    ("participate_sess_02", "Dự thi đợt 2",
     "SỐ THÍ SINH DỰ THI V-ACT 2026 ĐỢT 2 TẠI CÁC ĐIỂM THI", "Số thí sinh dự thi"),
    ("participate_all_sess", "Dự thi cả hai đợt",
     "SỐ THÍ SINH DỰ THI V-ACT 2026 CẢ HAI ĐỢT TẠI CÁC ĐIỂM THI", "Số thí sinh dự thi"),
]


def main():
    gdf = load_data()

    pages = []
    for column, tab, title, label in MAPS:
        make_map(gdf, column, title=title, label=label,
                 out_path=HERE / "maps" / f"{column}.html")
        pages.append((tab, f"maps/{column}.html"))

    make_index(pages, HERE / "index.html", title="Số thí sinh V-ACT 2026 theo tỉnh thành")


if __name__ == "__main__":
    main()
