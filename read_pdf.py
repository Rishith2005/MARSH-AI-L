import fitz

doc = fitz.open("t:\\SECURITY FRAMEWORK FOR AI MODELS\\AI Security Sandbox Setup.pdf")
with open("t:\\SECURITY FRAMEWORK FOR AI MODELS\\pdf_content.txt", "w", encoding="utf-8") as f:
    for page in doc:
        f.write(page.get_text())
        f.write("\n---\n")
print("Extraction complete.")
