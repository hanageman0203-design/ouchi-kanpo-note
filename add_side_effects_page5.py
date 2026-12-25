import csv

url = "https://medical.tsumura.co.jp/sites/default/files/resources/pdf/products/index/484.pdf"

rows = [
    [
        "間質性肺炎",
        "重大な副作用",
        "咳嗽、呼吸困難、発熱、肺音の異常等があらわれることがある。頻度不明。",
        "頻度不明",
        "TJ-3;TJ-8;TJ-9;TJ-10;TJ-11;TJ-12;TJ-14;TJ-15;TJ-19;TJ-20;TJ-29;TJ-41;TJ-51;TJ-62;TJ-90;TJ-96;TJ-104;TJ-107;TJ-111;TJ-114;TJ-121;TJ-50;TJ-54;TJ-56;TJ-57;TJ-68;TJ-76;TJ-88;TJ-100;TJ-109;TJ-113",
        url
    ],
    [
        "偽アルドステロン症",
        "重大な副作用",
        "低カリウム血症、血圧上昇、ナトリウム・体液の貯留、浮腫、体重増加等。血清カリウム値の測定等を十分に行う。",
        "頻度不明",
        "TJ-1;TJ-2;TJ-3;TJ-5;TJ-6;TJ-9;TJ-10;TJ-11;TJ-14;TJ-18;TJ-19;TJ-20;TJ-22;TJ-24;TJ-26;TJ-27;TJ-28;TJ-29;TJ-32;TJ-34;TJ-35;TJ-38;TJ-39;TJ-41;TJ-43;TJ-45;TJ-47;TJ-48;TJ-50;TJ-51;TJ-52;TJ-53;TJ-54;TJ-55;TJ-56;TJ-58;TJ-59;TJ-60;TJ-61;TJ-62;TJ-63;TJ-64;TJ-65;TJ-66;TJ-67;TJ-68;TJ-70;TJ-72;TJ-73;TJ-74;TJ-75;TJ-76;TJ-77;TJ-78;TJ-79;TJ-80;TJ-81;TJ-82;TJ-83;TJ-84;TJ-85;TJ-86;TJ-88;TJ-89;TJ-90;TJ-91;TJ-92;TJ-93;TJ-95;TJ-96;TJ-97;TJ-98;TJ-99;TJ-101;TJ-102;TJ-103;TJ-105;TJ-106;TJ-108;TJ-109;TJ-110;TJ-111;TJ-114;TJ-115;TJ-118;TJ-119;TJ-120;TJ-122;TJ-123;TJ-124;TJ-128;TJ-134;TJ-136;TJ-137;TJ-138",
        url
    ],
    [
        "うっ血性心不全・心室細動・心室頻拍",
        "重大な副作用",
        "動悸、息切れ、倦怠感、めまい、失神等の異常に注意する。Torsade de Pointesを含む。頻度不明。",
        "頻度不明",
        "TJ-68",
        url
    ],
    [
        "心不全",
        "重大な副作用",
        "体液貯留、急激な体重増加、息切れ、心胸比拡大、胸水等に注意する。頻度不明。",
        "頻度不明",
        "TJ-54",
        url
    ],
    [
        "ミオパチー",
        "重大な副作用",
        "低カリウム血症の結果として発現することがある。脱力感、四肢痙攣・麻痺等に注意する。頻度不明。",
        "頻度不明",
        "TJ-1;TJ-2;TJ-3;TJ-5;TJ-6;TJ-10;TJ-11;TJ-14;TJ-18;TJ-19;TJ-20;TJ-22;TJ-24;TJ-26;TJ-27;TJ-28;TJ-29;TJ-32;TJ-34;TJ-35;TJ-38;TJ-39;TJ-41;TJ-43;TJ-45;TJ-47;TJ-48;TJ-50;TJ-51;TJ-52;TJ-53;TJ-55;TJ-56;TJ-58;TJ-59;TJ-60;TJ-61;TJ-62;TJ-63;TJ-64;TJ-65;TJ-66;TJ-67;TJ-70;TJ-72;TJ-73;TJ-74;TJ-75;TJ-76;TJ-77;TJ-78;TJ-79;TJ-80;TJ-81;TJ-82;TJ-83;TJ-84;TJ-85;TJ-86;TJ-88;TJ-89;TJ-90;TJ-91;TJ-92;TJ-93;TJ-95;TJ-96;TJ-97;TJ-98;TJ-99;TJ-101;TJ-102;TJ-103;TJ-105;TJ-106;TJ-108;TJ-109;TJ-110;TJ-111;TJ-114;TJ-115;TJ-118;TJ-119;TJ-120;TJ-122;TJ-123;TJ-124;TJ-128;TJ-134;TJ-136;TJ-137;TJ-138",
        url
    ],
]

with open("tsumura_side_effects_2024.csv", "a", encoding="utf-8-sig", newline="") as f:
    writer = csv.writer(f)
    writer.writerows(rows)

print("5ページ目の副作用情報を追加しました:", len(rows), "件")
