import json
import os
import re
import random
from langchain_community.vectorstores import FAISS
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_core.documents import Document

# 1. Setup Constants
DB_FAISS_PATH = 'vectorstore/db_faiss'
DATASET_PATH = 'dataset.json'

# 2. Load the "Translator" (Converts text to numbers)
# We use a free, small, fast model from Hugging Face
embedding_model = HuggingFaceEmbeddings(model_name="sentence-transformers/all-MiniLM-L6-v2")

# 3. Greeting patterns and responses
GREETING_PATTERNS = [
    r'^(hi|hey|hello|hii+|hola|howdy)[\s!.?]*$',
    r'^good\s*(morning|afternoon|evening|day)[\s!.?]*$',
]

GREETING_RESPONSES = [
    "Hello! 👋 How can I help you today?",
    "Hi there! I'm here to help. What would you like to know about NeuroStack TaskFlow?",
    "Hey! 😊 Feel free to ask me anything about TaskFlow.",
    "Hello! Welcome to NeuroStack TaskFlow support. How can I assist you?",
]

THANKS_PATTERNS = [
    r'^(thanks|thank\s*you|thx|ty|thankyou)[\s!.?]*$',
    r'^(appreciate|appreciated)[\s!.?]*$',
]

THANKS_RESPONSES = [
    "You're welcome! 😊 Is there anything else I can help you with?",
    "Happy to help! Let me know if you have more questions.",
    "Glad I could assist! Feel free to ask if you need anything else.",
    "You're welcome! I'm here if you need more help.",
]

FAREWELL_PATTERNS = [
    r'^(bye|goodbye|see\s*you|cya|later)[\s!.?]*$',
]

FAREWELL_RESPONSES = [
    "Goodbye! Have a great day! 👋",
    "See you later! Don't hesitate to come back if you have questions.",
    "Bye! Take care! 😊",
]

def is_greeting(text: str) -> str | None:
    """Check if text is a greeting and return appropriate response type."""
    text_lower = text.lower().strip()
    
    for pattern in GREETING_PATTERNS:
        if re.match(pattern, text_lower, re.IGNORECASE):
            return "greeting"
    
    for pattern in THANKS_PATTERNS:
        if re.match(pattern, text_lower, re.IGNORECASE):
            return "thanks"
    
    for pattern in FAREWELL_PATTERNS:
        if re.match(pattern, text_lower, re.IGNORECASE):
            return "farewell"
    
    return None

def is_gibberish(text: str) -> bool:
    """Check if text appears to be gibberish or random characters."""
    text_clean = re.sub(r'[^a-zA-Z\s]', '', text.lower().strip())
    
    # Too short after cleaning
    if len(text_clean) < 2:
        return True
    
    # Check for repeated characters (like "aaaaaa" or "hhhhhh")
    if re.match(r'^(.)\1{3,}$', text_clean):
        return True
    
    # Check for random character sequences (no vowels or too many consonants in a row)
    words = text_clean.split()
    for word in words:
        if len(word) > 3:
            # Check if word has at least one vowel
            if not re.search(r'[aeiou]', word):
                return True
            # Check for too many consonants in a row (more than 4)
            if re.search(r'[^aeiou]{5,}', word):
                return True
    
    return False

def get_greeting_response(greeting_type: str) -> dict:
    """Return a friendly response for greetings."""
    if greeting_type == "greeting":
        response = random.choice(GREETING_RESPONSES)
    elif greeting_type == "thanks":
        response = random.choice(THANKS_RESPONSES)
    elif greeting_type == "farewell":
        response = random.choice(FAREWELL_RESPONSES)
    else:
        response = random.choice(GREETING_RESPONSES)
    
    return {
        "answer": response,
        "sources": [],
        "score": 0.0
    }

def create_vector_db():
    """Reads the dataset.json and creates the search index (FAISS)."""
    if not os.path.exists(DATASET_PATH):
        print("Error: dataset.json not found!")
        return

    # Load the textbook
    with open(DATASET_PATH, 'r') as f:
        data = json.load(f)

    # Convert to LangChain Documents
    documents = []
    for item in data:
        # We store the Q&A combined so the AI understands context
        page_content = f"Question: {item['question']}\nAnswer: {item['answer']}"
        # We store the specific Answer in metadata to retrieve it cleanly later
        documents.append(Document(page_content=page_content, metadata={"answer": item['answer']}))

    # Create the Vector Database
    print("Creating database... this might take a minute...")
    db = FAISS.from_documents(documents, embedding_model)
    db.save_local(DB_FAISS_PATH)
    print(f"Success! Database created with {len(documents)} items.")

def get_answer(query: str):
    """Searches the database for an answer."""
    
    # First, check if it's a greeting
    greeting_type = is_greeting(query)
    if greeting_type:
        return get_greeting_response(greeting_type)
    
    # Check if it's gibberish
    if is_gibberish(query):
        return {
            "answer": "I'm sorry, I didn't quite understand that. Could you please rephrase your question? I'm here to help with any questions about NeuroStack TaskFlow! 😊",
            "sources": [],
            "score": 0.0
        }
    
    # Load the database
    if not os.path.exists(DB_FAISS_PATH):
        create_vector_db()
    
    db = FAISS.load_local(DB_FAISS_PATH, embedding_model, allow_dangerous_deserialization=True)
    
    # Search for the 3 most similar items
    # The 'score' tells us how close the match is (Lower is better in FAISS L2 distance)
    results = db.similarity_search_with_score(query, k=3)
    
    # SAFETY CHECK: If the best match is too far away (Score > 1.0), say "I don't know".
    # Lowered threshold from 1.2 to 1.0 for stricter matching to prevent hallucination.
    if not results or results[0][1] > 1.0:
        return {
            "answer": "I appreciate your question, but I don't have specific information about that in my knowledge base. I'm specialized in helping with NeuroStack TaskFlow - feel free to ask me about features, pricing, integrations, or how to use the platform! 🙂",
            "sources": [],
            "score": float(results[0][1]) if results else 0
        }

    # If match is good, return the answer from the Metadata
    best_match = results[0][0]
    score = results[0][1]
    
    return {
        "answer": best_match.metadata['answer'],
        "sources": [doc.page_content for doc, s in results],
        "score": float(score)
    }

# This allows us to run 'python rag.py' to build the DB immediately
if __name__ == "__main__":
    create_vector_db()
