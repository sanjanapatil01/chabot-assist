import os
import sqlite3
import numpy as np
from datetime import datetime
import pdfplumber
from langchain.text_splitter import RecursiveCharacterTextSplitter
from sentence_transformers import SentenceTransformer
import faiss
from langdetect import detect

from PIL import Image
import pytesseract
from pdf2image import convert_from_path


class CampusDocumentProcessor:
    def __init__(self):
        self.db_path = "knowledge_base.db"
        self.embedding_model = SentenceTransformer("all-MiniLM-L6-v2")
        self.index_file = "faiss_index.bin"
        self.dimension = 384
        self.documents = []
        self.languages = []
        self.index = faiss.IndexFlatL2(self.dimension)

        self._ensure_database_schema()
        self._load_documents_from_db()

        if len(self.documents) > 0:
            print(f"🔄 Rebuilding FAISS index with {len(self.documents)} chunks...")
            embeddings = self.embedding_model.encode(self.documents)
            self.index.add(np.array(embeddings).astype("float32"))
            faiss.write_index(self.index, self.index_file)
        else:
            print("⚠️ No documents found in knowledge base yet.")

    def _ensure_database_schema(self):
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS document_chunks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    chunk TEXT,
                    source_file TEXT,
                    language TEXT
                )
            """)
            conn.commit()

    def _load_documents_from_db(self):
        if not os.path.exists(self.db_path):
            return
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT chunk, language FROM document_chunks")
            rows = cursor.fetchall()
            self.documents = [row[0] for row in rows]
            self.languages = [row[1] if row[1] else "unknown" for row in rows]

    def extract_text_from_pdf(self, filepath):
        """Extract text using pdfplumber with OCR fallback."""
        text = ""
        try:
            with pdfplumber.open(filepath) as pdf:
                for page in pdf.pages:
                    page_text = page.extract_text(x_tolerance=1, y_tolerance=1)
                    if page_text:
                        text += page_text + "\n"
        except Exception as e:
            print(f"⚠️ pdfplumber failed: {e}")

        if len(text.strip()) < 50:
            print("⚠️ No selectable text found → running OCR fallback...")
            text = self.ocr_pdf(filepath)

        return text

    def ocr_pdf(self, filepath):
        """OCR fallback for scanned PDFs."""
        text = ""
        try:
            images = convert_from_path(filepath)
            for i, img in enumerate(images):
                page_text = pytesseract.image_to_string(img)
                text += page_text + "\n"
                print(f"🖼️ OCR processed page {i+1}/{len(images)}")
        except Exception as e:
            print(f"❌ OCR failed: {e}")
        return text

    def process_and_store_document(self, filepath, source_file):
        print(f"🔍 Processing {source_file}")
        text_data = self.extract_text_from_pdf(filepath)
        print(f"📄 Extracted {len(text_data)} characters from {source_file}")

        if not text_data.strip():
            print("⚠️ No extractable text found.")
            return False

        splitter = RecursiveCharacterTextSplitter(
            chunk_size=250,
            chunk_overlap=50,
            separators=["\n\n", "\n", ".", " ", ""]
        )
        chunks = splitter.split_text(text_data)
        print(f"📚 Created {len(chunks)} chunks for FAISS storage")

        if not chunks:
            return False

        detected_languages = []
        for chunk in chunks:
            try:
                detected_languages.append(detect(chunk))
            except:
                detected_languages.append("unknown")

        embeddings = self.embedding_model.encode(chunks)
        self.index.add(np.array(embeddings).astype("float32"))
        self.documents.extend(chunks)
        self.languages.extend(detected_languages)

        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            for chunk, lang in zip(chunks, detected_languages):
                cursor.execute(
                    "INSERT INTO document_chunks (chunk, source_file, language) VALUES (?, ?, ?)",
                    (chunk, source_file, lang)
                )
            conn.commit()

        faiss.write_index(self.index, self.index_file)
        self._load_documents_from_db()
        print(f"✅ {source_file} stored with {len(chunks)} chunks.")
        return True

    def search_documents(self, query, limit=10):
        if not self.documents:
            print("⚠️ Knowledge base empty")
            return []

        query_emb = self.embedding_model.encode([query])
        distances, indices = self.index.search(np.array(query_emb).astype("float32"), limit)

        results = []
        for i, dist in zip(indices[0], distances[0]):
            if i < len(self.documents):
                results.append({
                    "content": self.documents[i],
                    "similarity_score": float(dist),
                    "metadata": {
                        "source_file": "uploaded_pdf",
                        "language": self.languages[i] if i < len(self.languages) else "unknown"
                    }
                })
        return results

    def get_statistics(self):
        categories, languages_count = {}, {}
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT source_file, COUNT(*) FROM document_chunks GROUP BY source_file")
            rows = cursor.fetchall()
            categories = {row[0]: row[1] for row in rows}

            cursor.execute("PRAGMA table_info(document_chunks)")
            columns = [row[1] for row in cursor.fetchall()]
            if "language" in columns:
                cursor.execute("SELECT language, COUNT(*) FROM document_chunks GROUP BY language")
                lang_rows = cursor.fetchall()
                languages_count = {row[0]: row[1] for row in lang_rows}

        return {
            "total_files": len(categories),
            "total_chunks": len(self.documents),
            "last_updated": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "categories": categories,
            "languages": languages_count
        }
