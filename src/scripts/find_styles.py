import pdfplumber

pdf_path = "Korg_EK50_Voice_names.pdf"
with pdfplumber.open(pdf_path) as pdf:
    for i, page in enumerate(pdf.pages):
        text = page.extract_text()
        if text and "Styles" in text:
            print(f"Page {i}: {text[:100]}")
