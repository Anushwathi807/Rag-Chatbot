from fastapi import FastAPI, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from rag import get_answer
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

