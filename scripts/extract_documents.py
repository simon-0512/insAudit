"""
文档提取脚本：将三份监管文档（PDF/DOCX/DOC）提取为 Markdown 格式
运行环境：Python 3.12+
依赖：pip install python-docx pdfplumber
"""
import pdfplumber
import docx
import os
import warnings

warnings.filterwarnings("ignore")

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCE_DIR = BASE_DIR
OUTPUT_DIR = os.path.join(BASE_DIR, "docs_extracted")

os.makedirs(OUTPUT_DIR, exist_ok=True)


def dedup_pdf_chars(text: str) -> str:
    """修复 PDF 提取时中文字符重复的问题"""
    result = []
    i = 0
    while i < len(text):
        if (
            i + 1 < len(text)
            and text[i] == text[i + 1]
            and ord(text[i]) > 127
            and text[i] not in "\n\r\t "
        ):
            result.append(text[i])
            i += 2
        else:
            result.append(text[i])
            i += 1
    return "".join(result)


def extract_pdf(filename: str, output_name: str):
    """提取 PDF 文档"""
    filepath = os.path.join(SOURCE_DIR, filename)
    print(f"提取 PDF: {filename}")
    with pdfplumber.open(filepath) as pdf:
        text_parts = []
        for page in pdf.pages:
            text = page.extract_text()
            if text:
                text_parts.append(text)
        content = "\n\n".join(text_parts)

    content = dedup_pdf_chars(content)
    output_path = os.path.join(OUTPUT_DIR, f"{output_name}.md")
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(f"# {output_name}\n\n{content}")
    print(f"  -> {output_path} ({len(content)} 字符)")


def extract_docx(filename: str, output_name: str):
    """提取 DOCX 文档"""
    filepath = os.path.join(SOURCE_DIR, filename)
    print(f"提取 DOCX: {filename}")
    doc = docx.Document(filepath)
    parts = []
    for para in doc.paragraphs:
        if para.text.strip():
            parts.append(para.text.strip())
    content = "\n\n".join(parts)

    output_path = os.path.join(OUTPUT_DIR, f"{output_name}.md")
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(f"# {output_name}\n\n{content}")
    print(f"  -> {output_path} ({len(content)} 字符)")


def extract_doc(filename: str, output_name: str):
    """提取 DOC 文档（使用 macOS textutil）"""
    filepath = os.path.join(SOURCE_DIR, filename)
    tmp_path = os.path.join(OUTPUT_DIR, f"{output_name}.txt")
    print(f"提取 DOC: {filename}")
    os.system(f'textutil -convert txt "{filepath}" -output "{tmp_path}"')
    with open(tmp_path, "r", encoding="utf-8") as f:
        content = f.read()

    output_path = os.path.join(OUTPUT_DIR, f"{output_name}.md")
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(f"# {output_name}（征求意见稿）\n\n{content}")
    print(f"  -> {output_path} ({len(content)} 字符)")


if __name__ == "__main__":
    extract_pdf("保险销售行为管理办法.pdf", "保险销售行为管理办法")
    extract_docx("互联网保险业务监管办法.docx", "互联网保险业务监管办法")
    extract_doc("金融产品网络营销管理办法（征求意见稿）.doc", "金融产品网络营销管理办法")
    print("\n全部提取完成！")
