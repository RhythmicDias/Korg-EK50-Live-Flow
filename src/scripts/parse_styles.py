import pdfplumber
import json

pdf_path = "Korg_EK50_Voice_names.pdf"
json_path = "storage/styles.json"

categories = {}
current_category = "Unknown"

with pdfplumber.open(pdf_path) as pdf:
    # Styles are on pages 29 to 31 (indices 28 to 30)
    for page_num in range(28, 31):
        page = pdf.pages[page_num]
        tables = page.extract_tables()
        for table in tables:
            for row in table:
                if not row or not row[0]:
                    continue
                
                col0 = row[0].strip()
                if col0.startswith("Category:"):
                    current_category = col0.split(":", 1)[1].strip()
                    if current_category not in categories:
                        categories[current_category] = []
                    continue
                
                if not col0.isdigit():
                    continue
                
                no = int(col0)
                name = row[1].strip() if row[1] else "Unknown"
                
                try:
                    msb = int(row[3])
                    lsb = int(row[4])
                    pc = int(row[5])
                except (ValueError, TypeError):
                    continue
                
                if current_category not in categories:
                    categories[current_category] = []
                    
                categories[current_category].append({
                    "no": no,
                    "name": name,
                    "msb": msb,
                    "lsb": lsb,
                    "program": pc + 1
                })

total_styles = sum(len(styles) for styles in categories.values())
print(f"Extracted {total_styles} styles from tables.")

with open(json_path, 'w') as f:
    json.dump(categories, f, indent=2)

print(f"Saved to {json_path}")
