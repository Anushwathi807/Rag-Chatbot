from fastapi import FastAPI, HTTPException, Depends, File, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from rag import get_answer, extract_text_from_file, create_vectorstore_from_text, get_answer_from_document
from typing import Optional, List
import uuid
from datetime import datetime

# 1. Initialize the App
app = FastAPI()

# 2. Allow the Frontend to talk to us (CORS)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allows all origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 3. Fake Database for Users (In-Memory)
# In a real app, this would be SQL. For the hackathon, a Dictionary is fine.
users_db = {} 
sessions = {} # Stores who is logged in

# 4. Chat History Storage (In-Memory)
# Structure: { user_email: { conversation_id: { "title": str, "messages": [...], "created_at": str } } }
chat_history = {}

# 5. Uploaded Document Storage (In-Memory)
# Structure: { user_email: { "vectorstore": FAISS, "filename": str } }
uploaded_documents = {}

# 5. Data Models (What the JSON looks like)
class UserAuth(BaseModel):
    email: str
    password: str

class ChatQuery(BaseModel):
    query: str
    token: str
    conversation_id: Optional[str] = None  # Optional: if None, uses current conversation

class TokenRequest(BaseModel):
    token: str

class Message(BaseModel):
    role: str
    content: str
    sources: Optional[List[str]] = None
    score: Optional[float] = None

class ConversationInfo(BaseModel):
    id: str
    title: str
    created_at: str
    message_count: int

# 6. API Endpoints

@app.get("/")
def home():
    return {"status": "Backend is running"}

@app.post("/signup")
def signup(user: UserAuth):
    if user.email in users_db:
        raise HTTPException(status_code=400, detail="User already exists")
    users_db[user.email] = user.password
    # Initialize empty chat history for new user
    chat_history[user.email] = {}
    return {"message": "User registered successfully"}

@app.post("/login")
def login(user: UserAuth):
    # Check if user exists and password matches
    if users_db.get(user.email) != user.password:
        raise HTTPException(status_code=401, detail="Invalid credentials")
    
    # Generate a fake "Session Token"
    token = str(uuid.uuid4())
    sessions[token] = user.email
    
    # Ensure user has chat history storage
    if user.email not in chat_history:
        chat_history[user.email] = {}
    
    return {"token": token}

@app.post("/chat")
def chat(request: ChatQuery):
    # Security Check: Is the user logged in?
    if request.token not in sessions:
        raise HTTPException(status_code=403, detail="Not authenticated")
    
    user_email = sessions[request.token]
    
    # Ensure user has chat history
    if user_email not in chat_history:
        chat_history[user_email] = {}
    
    # Determine conversation ID
    conversation_id = request.conversation_id
    if not conversation_id or conversation_id not in chat_history[user_email]:
        # Create a new conversation
        conversation_id = str(uuid.uuid4())
        chat_history[user_email][conversation_id] = {
            "title": request.query[:50] + "..." if len(request.query) > 50 else request.query,
            "messages": [],
            "created_at": datetime.now().isoformat()
        }
    
    # Add user message to history
    chat_history[user_email][conversation_id]["messages"].append({
        "role": "user",
        "content": request.query
    })
    
    # Ask the Brain
    response = get_answer(request.query)
    
    # Add bot response to history
    chat_history[user_email][conversation_id]["messages"].append({
        "role": "bot",
        "content": response["answer"],
        "sources": response.get("sources", []),
        "score": response.get("score")
    })
    
    # Return response with conversation ID
    return {
        **response,
        "conversation_id": conversation_id
    }

@app.post("/history")
def get_history(request: TokenRequest):
    """Get all conversations for a user."""
    if request.token not in sessions:
        raise HTTPException(status_code=403, detail="Not authenticated")
    
    user_email = sessions[request.token]
    
    if user_email not in chat_history:
        return {"conversations": []}
    
    conversations = []
    for conv_id, conv_data in chat_history[user_email].items():
        conversations.append({
            "id": conv_id,
            "title": conv_data["title"],
            "created_at": conv_data["created_at"],
            "message_count": len(conv_data["messages"])
        })
    
    # Sort by created_at descending (newest first)
    conversations.sort(key=lambda x: x["created_at"], reverse=True)
    
    return {"conversations": conversations}

@app.post("/conversation/{conversation_id}")
def get_conversation(conversation_id: str, request: TokenRequest):
    """Get messages for a specific conversation."""
    if request.token not in sessions:
        raise HTTPException(status_code=403, detail="Not authenticated")
    
    user_email = sessions[request.token]
    
    if user_email not in chat_history or conversation_id not in chat_history[user_email]:
        raise HTTPException(status_code=404, detail="Conversation not found")
    
    conv_data = chat_history[user_email][conversation_id]
    return {
        "id": conversation_id,
        "title": conv_data["title"],
        "messages": conv_data["messages"],
        "created_at": conv_data["created_at"]
    }

@app.post("/newchat")
def new_chat(request: TokenRequest):
    """Start a new conversation."""
    if request.token not in sessions:
        raise HTTPException(status_code=403, detail="Not authenticated")
    
    # Return empty conversation_id to signal frontend to start fresh
    return {"conversation_id": None, "message": "New chat started"}


# ===== NEW: Document Upload Endpoints =====

@app.post("/upload")
async def upload_document(token: str, file: UploadFile = File(...)):
    """Upload a PDF or text file for RAG queries."""
    if token not in sessions:
        raise HTTPException(status_code=403, detail="Not authenticated")
    
    user_email = sessions[token]
    
    # Validate file type
    allowed_extensions = ['.pdf', '.txt', '.text', '.md']
    filename = file.filename.lower()
    if not any(filename.endswith(ext) for ext in allowed_extensions):
        raise HTTPException(
            status_code=400, 
            detail=f"Invalid file type. Allowed: {', '.join(allowed_extensions)}"
        )
    
    # Read file content
    content = await file.read()
    
    # Extract text from file
    text = extract_text_from_file(content, file.filename)
    
    if not text or len(text.strip()) < 10:
        raise HTTPException(status_code=400, detail="Could not extract text from file or file is too short")
    
    # Create vectorstore from text
    vectorstore = create_vectorstore_from_text(text)
    
    if vectorstore is None:
        raise HTTPException(status_code=400, detail="Failed to create search index from document")
    
    # Store for this user
    uploaded_documents[user_email] = {
        "vectorstore": vectorstore,
        "filename": file.filename,
        "text_length": len(text)
    }
    
    return {
        "message": "Document uploaded successfully",
        "filename": file.filename,
        "text_length": len(text)
    }


@app.post("/chat-with-document")
def chat_with_document(request: ChatQuery):
    """Chat using the uploaded document instead of the default dataset."""
    if request.token not in sessions:
        raise HTTPException(status_code=403, detail="Not authenticated")
    
    user_email = sessions[request.token]
    
    # Check if user has an uploaded document
    if user_email not in uploaded_documents or "vectorstore" not in uploaded_documents[user_email]:
        raise HTTPException(status_code=400, detail="No document uploaded. Please upload a document first.")
    
    vectorstore = uploaded_documents[user_email]["vectorstore"]
    filename = uploaded_documents[user_email]["filename"]
    
    # Ensure user has chat history
    if user_email not in chat_history:
        chat_history[user_email] = {}
    
    # Determine conversation ID
    conversation_id = request.conversation_id
    if not conversation_id or conversation_id not in chat_history[user_email]:
        conversation_id = str(uuid.uuid4())
        chat_history[user_email][conversation_id] = {
            "title": f"[Doc: {filename[:20]}] {request.query[:30]}...",
            "messages": [],
            "created_at": datetime.now().isoformat()
        }
    
    # Add user message to history
    chat_history[user_email][conversation_id]["messages"].append({
        "role": "user",
        "content": request.query
    })
    
    # Get answer from uploaded document
    response = get_answer_from_document(request.query, vectorstore)
    
    # Add bot response to history
    chat_history[user_email][conversation_id]["messages"].append({
        "role": "bot",
        "content": response["answer"],
        "sources": response.get("sources", []),
        "score": response.get("score")
    })
    
    return {
        **response,
        "conversation_id": conversation_id,
        "document_name": filename
    }


@app.post("/clear-document")
def clear_document(request: TokenRequest):
    """Clear the uploaded document for the user."""
    if request.token not in sessions:
        raise HTTPException(status_code=403, detail="Not authenticated")
    
    user_email = sessions[request.token]
    
    if user_email in uploaded_documents:
        del uploaded_documents[user_email]
        return {"message": "Document cleared successfully"}
    
    return {"message": "No document to clear"}


@app.post("/document-status")
def document_status(request: TokenRequest):
    """Check if user has an uploaded document."""
    if request.token not in sessions:
        raise HTTPException(status_code=403, detail="Not authenticated")
    
    user_email = sessions[request.token]
    
    if user_email in uploaded_documents:
        return {
            "has_document": True,
            "filename": uploaded_documents[user_email]["filename"],
            "text_length": uploaded_documents[user_email]["text_length"]
        }
    
    return {"has_document": False, "filename": None, "text_length": 0}
