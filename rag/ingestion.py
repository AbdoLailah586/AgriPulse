"""
AgriPulse RAG Knowledge Ingestion Pipeline.
Loads, chunks, embeds, and indexes all engineering documentation into ChromaDB:
- Industrial standards & technical pump manuals (rag/kb/manuals/*.pdf)
- Domain FMEA specifications (rag/kb/fmea/*.md)
- Machine architecture & hardware reference (docs/tsnem/*.md)
- Application schemas & diagnostic rules (ml/src/ml_schemas.py, ml/src/diagnostics_engine.py)
"""

import shutil
from pathlib import Path

from langchain_chroma import Chroma
from langchain_community.document_loaders import PyPDFDirectoryLoader, TextLoader
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter

RAG_DIR = Path(__file__).resolve().parent
ROOT_DIR = RAG_DIR.parent
DOCS_DIR = RAG_DIR / "kb" / "manuals"
FMEA_DIR = RAG_DIR / "kb" / "fmea"
DB_DIR = RAG_DIR / "chroma_db"

CORE_DOCS = [
    ROOT_DIR / "docs" / "tsnem" / "AI_Technical_Architecture.md",
    ROOT_DIR / "docs" / "tsnem" / "Hardware_Team_Reference.md",
    ROOT_DIR / "docs" / "tsnem" / "Hardware_Procurement_Report.md",
    ROOT_DIR / "docs" / "SYSTEM_AUDIT_AND_RECONCILIATION.md",
]
CODE_FILES = [
    ROOT_DIR / "ml" / "src" / "ml_schemas.py",
    ROOT_DIR / "ml" / "src" / "diagnostics_engine.py",
]


def run_ingestion(rebuild: bool = True) -> int:
    documents = []

    if DOCS_DIR.is_dir():
        print(f"Loading PDF manuals from '{DOCS_DIR}'...")
        pdf_loader = PyPDFDirectoryLoader(str(DOCS_DIR))
        pdf_docs = pdf_loader.load()
        for doc in pdf_docs:
            doc.metadata["document_type"] = "technical_manual"
        documents.extend(pdf_docs)
        print(f"  Loaded {len(pdf_docs)} PDF page(s).")

    if FMEA_DIR.is_dir():
        print(f"Loading FMEA specifications from '{FMEA_DIR}'...")
        for fpath in sorted(FMEA_DIR.glob("*.md")):
            fdocs = TextLoader(str(fpath), encoding="utf-8").load()
            for doc in fdocs:
                doc.metadata["source"] = str(fpath.name)
                doc.metadata["document_type"] = "fmea_specification"
            documents.extend(fdocs)
            print(f"  Loaded FMEA: {fpath.name}")

    for fpath in CORE_DOCS:
        if fpath.is_file():
            cdocs = TextLoader(str(fpath), encoding="utf-8").load()
            for doc in cdocs:
                doc.metadata["source"] = str(fpath.name)
                doc.metadata["document_type"] = "engineering_architecture"
            documents.extend(cdocs)
            print(f"  Loaded Architecture: {fpath.name}")

    for fpath in CODE_FILES:
        if fpath.is_file():
            codedocs = TextLoader(str(fpath), encoding="utf-8").load()
            for doc in codedocs:
                doc.metadata["source"] = str(fpath.name)
                doc.metadata["document_type"] = "system_code_definition"
            documents.extend(codedocs)
            print(f"  Loaded Code: {fpath.name}")

    if not documents:
        print("No documents found to ingest!")
        return 0

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=750,
        chunk_overlap=120,
        separators=["\n## ", "\n### ", "\n\n", "\n", " ", ""],
    )
    chunks = splitter.split_documents(documents)
    print(f"Generated {len(chunks)} text chunks from {len(documents)} source documents/pages.")

    embeddings = HuggingFaceEmbeddings(model_name="sentence-transformers/all-MiniLM-L6-v2")
    if rebuild and DB_DIR.exists():
        shutil.rmtree(DB_DIR)

    Chroma.from_documents(documents=chunks, embedding=embeddings, persist_directory=str(DB_DIR))
    print(f"Ingestion successfully completed! Vector DB saved to '{DB_DIR}'.")
    return len(chunks)


if __name__ == "__main__":
    run_ingestion()
