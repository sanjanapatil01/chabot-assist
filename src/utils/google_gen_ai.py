import os
import google.generativeai as genai
from dotenv import load_dotenv
from .document_processor import CampusDocumentProcessor

# Load environment variables
load_dotenv()

# ✅ Configure Gemini API key
api_key = os.getenv("GOOGLE_API_KEY")
if not api_key:
    raise RuntimeError(
        "❌ GOOGLE_API_KEY not found in .env! Please add GOOGLE_API_KEY=your_api_key to your .env file."
    )

genai.configure(api_key=api_key)

class GoogleAPIHandler:
    def __init__(self):
        # ✅ Default to Gemini 2.5 Flash (best for production)
        preferred_model = "gemini-2.5-flash"

        print(f"🔧 Trying Gemini model: {preferred_model}")
        try:
            self.model = genai.GenerativeModel(preferred_model)
            print(f"✅ Using Gemini model: {preferred_model}")
        except Exception as e:
            print(f"⚠️ Model {preferred_model} not available: {e}")
            print("🔄 Falling back to gemini-1.5-flash")
            self.model = genai.GenerativeModel("gemini-1.5-flash")

        self.doc_processor = CampusDocumentProcessor()

    def _build_context_prompt(self, query: str):
        """Builds a structured prompt for Gemini based on document search results."""
        kb_results = self.doc_processor.search_documents(query, limit=10)

        if kb_results:
            context = "\n\n".join([f"- {r['content']}" for r in kb_results])
        else:
            context = "NO_CONTEXT_FOUND"

        prompt = f"""
You are a helpful campus assistant that answers strictly using the provided campus document context.

CONTEXT:
{context}

QUESTION:
{query}

INSTRUCTIONS:
- Always begin your answer with: "According to our campus documents,"
- If the context contains a list of fees, output them in the exact structured format:
  * Admission Fee: <amount>
  * Tuition Fee*: <amount>
  * Internal Examination Fee: <amount>
  * Library Fee: <amount>
  * Co-curricular Activity: <amount>
  * Development Fee: <amount>
  Then calculate and display: "The total calculated fee is <total>."
- If there are footnotes (e.g. Tuition Fee subject to variation, GU fees subject to change), include them under "Please note the following:" and format them as bullet points.
- Never invent or guess data that is not in the context.
- If no data found, say: "According to our campus documents, no relevant information found."
"""

        return prompt, kb_results

    def generate_response(self, query: str):
        """Generates a text response using Gemini with full error handling."""
        try:
            prompt, kb_results = self._build_context_prompt(query)

            # 🖨️ Debugging: log retrieved chunks in server console
            print("\n🔎 Top Retrieved Chunks:")
            for i, r in enumerate(kb_results, start=1):
                print(f"[{i}] Score: {r['similarity_score']:.4f}")
                print(r['content'][:200], "\n" + "-" * 50)

            response = self.model.generate_content(prompt)

            if response and response.candidates:
                return response.candidates[0].content.parts[0].text.strip()

            return (
                "According to our campus documents, I could not extract an answer from the available context."
            )

        except Exception as e:
            error_msg = str(e)
            print(f"❌ Gemini API Error: {error_msg}")

            if "quota" in error_msg.lower() or "limit" in error_msg.lower():
                return (
                    "⚠️ According to our campus documents, I cannot answer right now "
                    "because the free-tier limit for Gemini API has been reached. "
                    "Please wait or upgrade your plan."
                )

            if "not found" in error_msg.lower() or "404" in error_msg:
                return (
                    "⚠️ According to our campus documents, the selected Gemini model is not available. "
                    "Please verify your API key and model name."
                )

            return "An unexpected error occurred while generating the response."

    def chat(self, message: str):
        """Wraps response in an object with `.response` attribute to match home.py expectations."""
        text_response = self.generate_response(message)

        class ResponseObject:
            def __init__(self, text):
                self.response = text

        return ResponseObject(text_response)
