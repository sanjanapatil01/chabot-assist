import os
import sqlite3
from flask import render_template, request, redirect, url_for, flash, jsonify
from flask_login import login_required
from werkzeug.utils import secure_filename

from ..app import app
from ..utils.document_processor import CampusDocumentProcessor

doc_processor = CampusDocumentProcessor()

UPLOAD_FOLDER = "uploads"
ALLOWED_EXTENSIONS = {"pdf"}

os.makedirs(UPLOAD_FOLDER, exist_ok=True)

def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS

@app.route("/admin/documents")
@login_required
def document_management():
    stats = doc_processor.get_statistics()
    return render_template("admin/documents.html", stats=stats)

@app.route("/admin/upload_document", methods=["POST"])
@login_required
def upload_document():
    if "file" not in request.files:
        flash("No file selected", "error")
        return redirect(url_for("document_management"))

    file = request.files["file"]
    if file.filename == "":
        flash("No file selected", "error")
        return redirect(url_for("document_management"))

    if file and allowed_file(file.filename):
        filename = secure_filename(file.filename)
        filepath = os.path.join(UPLOAD_FOLDER, filename)
        file.save(filepath)

        try:
            print(f"\n🔄 Processing uploaded file: {filename}")
            success = doc_processor.process_and_store_document(filepath, source_file=filename)
            if success:
                stats = doc_processor.get_statistics()
                chunk_count = stats["categories"].get(filename, 0)
                flash(f"✅ Successfully processed {filename}! Created {chunk_count} chunks.", "success")
                print(f"✅ {filename} processed. Total chunks: {chunk_count}")
            else:
                flash(f"❌ Failed to process {filename} (no text or chunks found).", "error")
        except Exception as e:
            flash(f"Error processing document: {str(e)}", "error")
            print(f"❌ Processing error: {e}")
        finally:
            try:
                os.remove(filepath)
            except:
                pass
    else:
        flash("Invalid file type. Please upload a valid PDF.", "error")

    return redirect(url_for("document_management"))
