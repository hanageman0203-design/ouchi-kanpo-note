import pdfplumber
import re

PDF_FILE = "tsumura_products.pdf"
OUTPUT_FILE = "tsumura_page4_extracted.txt"

results = []

with pdfplumber.open(PDF_FILE) as pdf:
    page = pdf.pages[3]
    words = page.extract_words()

    columns = {"左": [], "中央": [], "右": []}

    for word in words:
        x = (word["x0"] + word["x1"]) / 2

        if x < 210:
            columns["左"].append(word)
        elif x < 395:
            columns["中央"].append(word)
        else:
            columns["右"].append(word)

    for column_name, items in columns.items():
        items.sort(key=lambda w: (w["top"], w["x0"]))

        lines = []

        for word in items:
            y = word["top"]

            if not lines or abs(lines[-1]["y"] - y) > 3:
                lines.append({"y": y, "words": [word["text"]]})
            else:
                lines[-1]["words"].append(word["text"])

        text_lines = ["".join(line["words"]) for line in lines]

        current_code = None
        collecting = False
        indication_lines = []
        dosage = ""

        for line in text_lines:
            match = re.search(r"〔TJ-(\d+)〕", line)

            if match:
                if current_code and indication_lines:
                    results.append(
                        f"〔TJ-{current_code}〕\n"
                        + "\n".join(indication_lines)
                        + (f"\n{dosage}" if dosage else "")
                    )

                current_code = match.group(1)
                collecting = False
                indication_lines = []
                dosage = ""
                continue

            if not current_code:
                continue

            if "効能又は効果" in line:
                collecting = True
                continue

            if collecting and "用量" in line:
                dosage = line[line.find("用量"):]
                collecting = False
                continue

            if collecting:
                indication_lines.append(line)

        if current_code and indication_lines:
            results.append(
                f"〔TJ-{current_code}〕\n"
                + "\n".join(indication_lines)
                + (f"\n{dosage}" if dosage else "")
            )

with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
    f.write("\n\n==============================\n\n".join(results))

print(f"抽出した製品数: {len(results)}")
print(f"確認用ファイル: {OUTPUT_FILE}")
